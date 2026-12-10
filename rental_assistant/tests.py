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
        message['tool_calls'] = [{
            'id': 'call-test',
            'type': 'function',
            'function': {'name': tool, 'arguments': json.dumps(args)},
        }]
    choice = {'message': message, 'finish_reason': 'tool_calls' if tool else 'stop'}
    response = Mock(status_code=200)
    response.json.return_value = {'choices': [choice]}
    return response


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

    def ask_search(self, post, question, filters, summary):
        post.reset_mock()
        post.side_effect = [
            provider_reply(tool='search_listings', args=filters),
            provider_reply(summary),
            provider_reply('ALLOW'),
        ]
        response = self.ask(question)
        self.assertEqual(post.call_count, 3)
        return response

    @patch('rental_assistant.llm.requests.post')
    def test_unrelated_turn_preserves_filters_and_is_excluded_from_next_prompt(self, post):
        self.client.force_login(self.renter)
        self.ask_search(post, 'Find homes in Uttara.', {'area': 'Uttara'}, 'Here are homes in Uttara.')
        post.side_effect = [provider_reply(tool='out_of_scope', args={})]
        question = 'Give me python code to print the sum of 1 to 100'
        refused = self.ask(question)
        self.assertContains(refused, RENTAL_REDIRECT)
        self.assertNotContains(refused, 'id="matching-homes"')
        self.assertEqual(self.client.session['rental_search']['criteria'], {'area': 'Uttara'})
        response = self.ask_search(post, 'Just the family ones', {'area': 'Uttara', 'types': ['family']},
                                   'These are the family homes in Uttara.')
        self.assertContains(response, 'These are the family homes in Uttara.')
        lookup, _, _ = post.call_args_list
        followup = lookup.kwargs['json']['messages']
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
                first = self.ask_search(post, '3 bedrooms and 2 bathrooms', {'bedrooms': 3, 'bathrooms': 2},
                                        'Matches with known room counts.')
                self.assertNotIn(unknown, first.context['page'])
                broad = self.ask_search(post, broad_request, {'area': 'Uttara'}, 'Here are the available Uttara homes.')
                self.assertIn(unknown, broad.context['page'])
                lookup, _, _ = post.call_args_list
                prompt = lookup.kwargs['json']['messages']
                self.assertEqual([m['role'] for m in prompt], ['system', 'user'])
                self.assertEqual(json.loads(prompt[-1]['content'])['current_filters'], {})
                self.ask_search(post, 'Show all the homes in that area under 25k',
                                {'area': 'Uttara', 'max_rent': 25000}, 'Here are the homes within budget.')
                lookup, _, _ = post.call_args_list
                prompt = lookup.kwargs['json']['messages']
                self.assertEqual(json.loads(prompt[-1]['content'])['current_filters'], {'area': 'Uttara'})
                self.assertIn(broad_request, [m['content'] for m in prompt])
                self.assertNotIn('3 bedrooms and 2 bathrooms', [m['content'] for m in prompt])

    @patch('rental_assistant.llm.requests.post')
    def test_minimums_and_followups(self, post):
        rooms = dict(types=['family'], bedrooms=3, dining_rooms=1, balconies=1, bathrooms=2)
        budget = dict(rooms, area='Uttara', min_rent=20000, max_rent=25000)
        self.client.force_login(self.renter)
        question = ('Find me a family home which has minimum these requirements: '
                    '3 bedrooms, 1 dine-in room, 1 balcony, 2 bathrooms')
        response = self.ask_search(post, question, rooms, 'Three homes fit.')
        self.assertEqual(response.context['page'].paginator.count, 3)
        lookup, summary, review = post.call_args_list
        for request in (lookup, summary, review):
            self.assertEqual(request.args[0], 'https://api.groq.com/openai/v1/chat/completions')
            self.assertEqual(request.kwargs['headers']['Authorization'], 'Bearer unit-test-only')
            self.assertEqual(request.kwargs['json']['model'], 'openai/gpt-oss-20b')
        self.assertEqual(lookup.kwargs['json']['tool_choice'], 'required')
        self.assertEqual(summary.kwargs['json']['tool_choice'], 'none')
        response = self.ask_search(post, 'In Uttara between BDT 20,000 and 25k', budget, 'Two homes fit.')
        lookup, _, _ = post.call_args_list
        followup = lookup.kwargs['json']['messages']
        self.assertEqual(json.loads(followup[-1]['content'])['current_filters'], rooms)
        self.assertIn('Three homes fit.', [m['content'] for m in followup])
        self.assertEqual(response.context['page'].paginator.count, 2)
        response = self.ask_search(post, 'Under 25k', dict(budget, max_strict=True), 'Park Flat is within your budget.')
        self.assertEqual(list(response.context['page']), [self.home])
        self.assertContains(response, self.home.description)
        self.assertContains(response, self.home.get_absolute_url())
        self.assertContains(response, 'Park Flat is within your budget.')
        _, summary, _ = post.call_args_list
        tool_result = summary.kwargs['json']['messages'][-1]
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
        self.client.force_login(self.renter)
        response = self.ask_search(post, 'Family homes in Nowhere', {'area': 'Nowhere', 'types': ['family']},
                                   'No matching homes.')
        self.assertEqual(response.context['page'].paginator.count, 0)
        post.side_effect = [
            provider_reply(tool='clarify', args={'question': 'Which area do you prefer?'}),
            provider_reply('ALLOW'),
        ]
        self.assertContains(self.ask('hello'), 'Which area do you prefer?')

    @patch('rental_assistant.llm.requests.post')
    def test_provider_failures_preserve_search(self, post):
        self.client.force_login(self.renter)
        self.ask_search(post, 'In Uttara', {'area': 'Uttara'}, 'Found homes.')
        state = self.client.session['rental_search']
        failures = {
            'unsupported filter': [provider_reply(tool='search_listings', args={'status': 'booked'})],
            'negative room count': [provider_reply(tool='search_listings', args={'bedrooms': -1})],
            'unknown tool': [provider_reply(tool='other_tool', args={})],
            'summary timeout': [provider_reply(tool='search_listings', args={}), requests.Timeout()],
        }
        for reason, replies in failures.items():
            with self.subTest(reason=reason):
                post.side_effect = replies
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
        self.ask_search(post, 'Show homes in Banani', {'area': 'Banani'}, 'Here are the lowest-priced matches.')
        _, summary, _ = post.call_args_list
        facts = json.loads(summary.kwargs['json']['messages'][-1]['content'])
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
