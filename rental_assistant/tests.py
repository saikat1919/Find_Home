import json
from unittest.mock import Mock, patch

import requests
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import UserProfile
from listings.models import HouseListing
from .llm import RENTAL_REDIRECT


def provider_reply(content=None, tool=None, args=None):
    message = {'role': 'assistant', 'content': content}
    if tool:
        message['tool_calls'] = [{'id': 'call-test', 'type': 'function', 'function': {
            'name': tool, 'arguments': json.dumps(args),
        }}]
    choice = {'message': message, 'finish_reason': 'tool_calls' if tool else 'stop'}
    return Mock(**{'json.return_value': {'choices': [choice]}})


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}, GROQ_API_KEY='unit-test-only', GROQ_MODEL='openai/gpt-oss-20b')
class RentalAssistantTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user('test-owner')
        cls.renter = User.objects.create_user('test-renter')
        UserProfile.objects.create(user=cls.owner, user_type='owner')
        UserProfile.objects.create(user=cls.renter, user_type='renter')
        defaults = dict(owner=cls.owner, area='Uttara', address='Road 4', house_type='family',
                        bedrooms=3, dining_rooms=1, balconies=1, bathrooms=2, rent=22000,
                        description='Sunny flat overlooking the park.')
        cls.home = HouseListing.objects.create(title='Park Flat', **defaults)
        for title, differences in [
            ('Small Flat', {'bedrooms': 2}), ('Unknown Rooms', {'bathrooms': None}),
            ('Booked Flat', {'status': 'booked'}), ('Flagged Flat', {'is_reported': True}),
            ('Other Area', {'area': 'Mirpur'}), ('Higher Rent', {'rent': 25000}),
            ('Bachelor Flat', {'house_type': 'bachelor_female'}),
        ]:
            HouseListing.objects.create(title=title, **(defaults | differences))
        cls.url = reverse('rental_assistant')

    def ask(self, question):
        return self.client.post(self.url, {'question': question}, follow=True)

    @patch('rental_assistant.llm.requests.post')
    def test_unrelated_turn_preserves_filters_and_is_excluded_from_next_prompt(self, post):
        self.client.force_login(self.renter)
        post.side_effect = [
            provider_reply(tool='search_listings', args={'area': 'Uttara'}),
            provider_reply('Here are homes in Uttara.'), provider_reply('ALLOW'),
            provider_reply(tool='out_of_scope', args={}),
            provider_reply(tool='search_listings', args={'area': 'Uttara', 'types': ['family']}),
            provider_reply('These are the family homes in Uttara.'), provider_reply('ALLOW'),
        ]
        self.ask('Find homes in Uttara.')
        question = 'Give me python code to print the sum of 1 to 100'
        refused = self.ask(question)
        self.assertContains(refused, RENTAL_REDIRECT)
        self.assertNotContains(refused, 'id="matching-homes"')
        self.assertEqual(self.client.session['rental_search']['criteria'], {'area': 'Uttara'})
        response = self.ask('Just the family ones')
        self.assertContains(response, 'These are the family homes in Uttara.')
        followup = post.call_args_list[4].kwargs['json']['messages']
        self.assertNotIn(question, [entry['content'] for entry in followup])

    @patch('rental_assistant.llm.requests.post')
    def test_free_text_cannot_bypass_scope_through_either_tool(self, post):
        self.client.force_login(self.renter)
        cases = [
            ('Give me python code to print the sum of 1 to 100', 'print(sum(range(1, 101)))',
             [provider_reply(tool='clarify', args={'question': 'print(sum(range(1, 101)))'})]),
            ('Find homes and also give me a cake recipe', 'Mix eggs and flour.',
             [provider_reply(tool='search_listings', args={}), provider_reply('Mix eggs and flour.'),
              provider_reply('BLOCK')]),
            ('What is the capital of France?', 'The answer is Paris.',
             [provider_reply(tool='clarify', args={'question': 'The answer is Paris.'}),
              provider_reply('unrecognized verdict')]),
        ]
        for question, disallowed_answer, responses in cases:
            with self.subTest(question=question):
                post.side_effect = responses
                response = self.ask(question)
                self.assertContains(response, RENTAL_REDIRECT)
                self.assertNotContains(response, disallowed_answer)
                self.assertNotIn(disallowed_answer, str(self.client.session['rental_search']['history']))
                self.assertNotContains(response, 'id="matching-homes"')

    @patch('rental_assistant.llm.requests.post')
    def test_failed_tool_selection_never_displays_provider_text(self, post):
        self.client.force_login(self.renter)
        rejected = Mock(status_code=400)
        rejected.json.return_value = {'error': {
            'code': 'tool_use_failed', 'failed_generation': 'Private provider output',
        }}
        for response in (rejected, provider_reply('Private provider output')):
            with self.subTest(response=response):
                post.return_value = response
                page = self.ask('Write a program for me')
                self.assertContains(page, RENTAL_REDIRECT)
                self.assertNotContains(page, 'Private provider output')

    @patch('rental_assistant.llm.requests.post')
    def test_browsing_all_homes_after_a_room_search(self, post):
        self.client.force_login(self.renter)
        unknown = HouseListing.objects.get(title='Unknown Rooms')
        for broad_request in (
            'Show me all the home available in Uttara',
            'Show me all the homes that are available for rent in Uttara. Both for bachelor and family',
        ):
            with self.subTest(question=broad_request):
                self.client.post(self.url, {'reset': '1'})
                post.reset_mock()
                post.side_effect = [
                    provider_reply(tool='search_listings', args={'bedrooms': 3, 'bathrooms': 2}),
                    provider_reply('Matches with known room counts.'), provider_reply('ALLOW'),
                    provider_reply(tool='search_listings', args={'area': 'Uttara'}),
                    provider_reply('Here are the available Uttara homes.'), provider_reply('ALLOW'),
                    provider_reply(tool='search_listings', args={'area': 'Uttara', 'max_rent': 25000}),
                    provider_reply('Here are the homes within budget.'), provider_reply('ALLOW'),
                ]
                first = self.ask('3 bedrooms and 2 bathrooms')
                self.assertNotIn(unknown, first.context['page'])
                broad = self.ask(broad_request)
                self.assertIn(unknown, broad.context['page'])
                prompt = post.call_args_list[3].kwargs['json']['messages']
                self.assertEqual([m['role'] for m in prompt], ['system', 'user'])
                self.assertEqual(json.loads(prompt[-1]['content'])['current_filters'], {})
                self.ask('Show all the homes in that area under 25k')
                prompt = post.call_args_list[6].kwargs['json']['messages']
                self.assertEqual(json.loads(prompt[-1]['content'])['current_filters'], {'area': 'Uttara'})
                self.assertIn(broad_request, [m['content'] for m in prompt])
                self.assertNotIn('3 bedrooms and 2 bathrooms', [m['content'] for m in prompt])

    @patch('rental_assistant.llm.requests.post')
    def test_minimums_and_followups(self, post):
        rooms = dict(types=['family'], bedrooms=3, dining_rooms=1, balconies=1, bathrooms=2)
        budget = dict(rooms, area='Uttara', min_rent=20000, max_rent=25000)
        post.side_effect = [
            provider_reply(tool='search_listings', args=rooms), provider_reply('Three homes fit.'), provider_reply('ALLOW'),
            provider_reply(tool='search_listings', args=budget), provider_reply('Two homes fit.'), provider_reply('ALLOW'),
            provider_reply(tool='search_listings', args=dict(budget, max_strict=True)),
            provider_reply('Park Flat is within your budget.'), provider_reply('ALLOW'),
        ]
        self.client.force_login(self.renter)
        response = self.ask('Find me a family home which has minimum these requirements: '
                            '3 bedrooms, 1 dine-in room, 1 balcony, 2 bathrooms')
        self.assertEqual(response.context['page'].paginator.count, 3)
        lookup, summary, review = post.call_args_list
        for request in (lookup, summary, review):
            self.assertEqual(request.args[0], 'https://api.groq.com/openai/v1/chat/completions')
            self.assertEqual(request.kwargs['headers']['Authorization'], 'Bearer unit-test-only')
            self.assertEqual(request.kwargs['json']['model'], 'openai/gpt-oss-20b')
        self.assertEqual(lookup.kwargs['json']['tool_choice'], 'required')
        self.assertEqual(summary.kwargs['json']['tool_choice'], 'none')
        response = self.ask('In Uttara between BDT 20,000 and 25k')
        followup = post.call_args_list[3].kwargs['json']['messages']
        self.assertEqual(json.loads(followup[-1]['content'])['current_filters'], rooms)
        self.assertIn('Three homes fit.', [m['content'] for m in followup])
        self.assertEqual(response.context['page'].paginator.count, 2)
        response = self.ask('Under 25k')
        self.assertEqual(list(response.context['page']), [self.home])
        self.assertContains(response, self.home.description)
        self.assertContains(response, self.home.get_absolute_url())
        self.assertContains(response, 'Park Flat is within your budget.')
        tool_result = post.call_args_list[-2].kwargs['json']['messages'][-1]
        self.assertEqual(tool_result['role'], 'tool')
        self.assertEqual(tool_result['tool_call_id'], 'call-test')
        facts = json.loads(tool_result['content'])
        self.assertEqual(facts['total_matches'], 1)
        self.assertEqual(facts['listings'][0]['title'], self.home.title)
        self.assertNotIn('contact_phone', facts['listings'][0])
        self.assertNotIn('owner', facts['listings'][0])
        self.home.status = 'booked'
        self.home.save()
        refreshed = self.client.get(self.url)
        self.assertEqual(refreshed.context['page'].paginator.count, 0)
        self.assertNotContains(refreshed, 'Park Flat is within your budget.')
        self.client.post(self.url, {'reset': '1'})
        self.assertNotIn('rental_search', self.client.session)

    @patch('rental_assistant.llm.requests.post')
    def test_access_and_unknown_area(self, post):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.url, {'question': 'all homes'}).status_code, 403)
        post.assert_not_called()
        post.side_effect = [
            provider_reply(tool='search_listings', args={'area': 'Nowhere', 'types': ['family']}),
            provider_reply('No matching homes.'), provider_reply('ALLOW'),
            provider_reply(tool='clarify', args={'question': 'Which area do you prefer?'}), provider_reply('ALLOW'),
        ]
        self.client.force_login(self.renter)
        self.assertEqual(self.ask('Family homes in Nowhere').context['page'].paginator.count, 0)
        self.assertContains(self.ask('hello'), 'Which area do you prefer?')

    @patch('rental_assistant.llm.requests.post')
    def test_provider_failures_preserve_search(self, post):
        self.client.force_login(self.renter)
        post.side_effect = [
            provider_reply(tool='search_listings', args={'area': 'Uttara'}), provider_reply('Found homes.'), provider_reply('ALLOW'),
            provider_reply(tool='search_listings', args={'status': 'booked'}),
            provider_reply(tool='search_listings', args={'bedrooms': -1}),
            provider_reply(tool='other_tool', args={}),
            provider_reply(tool='search_listings', args={}), requests.Timeout(),
        ]
        self.ask('In Uttara')
        state = self.client.session['rental_search']
        for _ in range(4):
            failed = self.ask('Try again')
            self.assertTrue(failed.context['error'])
            self.assertEqual(failed.context['draft'], 'Try again')
            self.assertEqual(self.client.session['rental_search'], state)

    @override_settings(GROQ_API_KEY='')
    @patch('rental_assistant.llm.requests.post')
    def test_missing_key(self, post):
        self.client.force_login(self.renter)
        self.assertContains(self.ask('Find homes'), 'API key')
        post.assert_not_called()

    @patch('rental_assistant.llm.requests.post')
    def test_tool_returns_one_page_and_pagination_uses_live_data(self, post):
        self.client.force_login(self.renter)
        for index in range(10):
            HouseListing.objects.create(owner=self.owner, area='Banani', rent=12000 + index,
                                        title=f'Flat {index}', house_type='family')
        post.side_effect = [
            provider_reply(tool='search_listings', args={'area': 'Banani'}),
            provider_reply('Here are the lowest-priced matches.'), provider_reply('ALLOW'),
        ]
        self.ask('Show homes in Banani')
        facts = json.loads(post.call_args_list[-2].kwargs['json']['messages'][-1]['content'])
        self.assertEqual(facts['total_matches'], 10)
        self.assertEqual([item['title'] for item in facts['listings']],
                         [f'Flat {index}' for index in range(8)])
        self.assertContains(self.client.get(self.url, {'page': 2}), 'Flat 9')
        self.assertEqual(post.call_count, 3)

    def test_owner_can_supply_missing_counts(self):
        old = HouseListing.objects.get(title='Unknown Rooms')
        rooms = dict(bedrooms=3, bathrooms=2, balconies=1, dining_rooms=1)
        self.client.force_login(self.renter)
        self.assertEqual(self.client.post(old.get_absolute_url(), rooms).status_code, 403)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(old.get_absolute_url(), rooms), old.get_absolute_url())
        old.refresh_from_db()
        self.assertEqual(old.bathrooms, 2)
