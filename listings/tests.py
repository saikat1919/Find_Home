from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from chat.models import ChatMessage
from .models import Comment, HouseListing, Interest, Report


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class RentalWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user('listing-owner', email='owner@example.test')
        cls.renter = User.objects.create_user('listing-renter')
        UserProfile.objects.create(user=cls.owner, user_type='owner')
        UserProfile.objects.create(user=cls.renter, user_type='renter')
        cls.listing = HouseListing.objects.create(
            owner=cls.owner, title='Garden flat', area='Banani', house_type='family', rent=18000,
        )

    def setUp(self):
        self.owner_client = Client()
        self.owner_client.force_login(self.owner)
        self.renter_client = Client()
        self.renter_client.force_login(self.renter)

    def test_registration_login_and_logout(self):
        password = 'workflow-test-password'
        for role in ('owner', 'renter'):
            with self.subTest(role=role):
                client = Client()
                username = 'workflow-' + role
                response = client.post(reverse('register'), {
                    'user_type': role, 'username': username, 'first_name': role,
                    'last_name': 'Test', 'email': role + '@example.test',
                    'password1': password, 'password2': password,
                }, follow=True)
                self.assertTemplateUsed(response, f'listings/dashboard/{role}.html')

                client.post(reverse('logout'))
                self.assertEqual(client.get(reverse('dashboard')).status_code, 302)
                login_response = client.post(reverse('login'), {'username': username, 'password': password})
                self.assertRedirects(login_response, reverse('dashboard'))

    def test_owner_posts_a_listing_and_renter_finds_it(self):
        response = self.owner_client.post(reverse('create_listing'), {
            'title': 'Workflow flat', 'area': 'Uttara', 'address': 'Road 4',
            'description': 'Sunny flat', 'house_type': 'family', 'rent': '20000',
            'bedrooms': 3, 'contact_phone': '12345', 'contact_email': self.owner.email,
            'images': SimpleUploadedFile('flat.gif', b'GIF89a', content_type='image/gif'),
        })
        self.assertRedirects(response, reverse('dashboard'))
        listing = HouseListing.objects.get(owner=self.owner, title='Workflow flat')
        image = listing.images.get().image
        self.assertTrue(image.storage.exists(image.name))
        search = self.renter_client.get(reverse('home'), {
            'query': 'Uttara', 'house_type': 'family', 'min_rent': 19000, 'max_rent': 22000,
        })
        self.assertContains(search, listing.title)
        self.assertContains(self.renter_client.get(listing.get_absolute_url()), 'Sunny flat')

    def test_renter_saves_and_unsaves_a_listing(self):
        save_url = reverse('save_listing', args=[self.listing.pk])
        saved = self.renter_client.post(save_url)
        self.assertTrue(saved.json()['saved'])
        self.assertContains(self.renter_client.get(reverse('dashboard')), self.listing.title)
        unsaved = self.renter_client.post(save_url)
        self.assertFalse(unsaved.json()['saved'])

    def test_owner_can_read_a_message_from_an_interested_renter(self):
        interest_url = reverse('show_interest', args=[self.listing.pk])
        chat_url = reverse('chat_view', args=[self.listing.pk])
        self.assertTrue(self.renter_client.post(interest_url).json()['success'])
        self.assertFalse(self.renter_client.post(interest_url).json()['success'])
        self.assertEqual(Interest.objects.get().renter, self.renter)
        notice_url = reverse('open_notification', args=['interest', Interest.objects.get().pk])
        self.assertContains(self.owner_client.get(reverse('dashboard')), notice_url)
        self.assertRedirects(self.owner_client.post(notice_url), f'{chat_url}?renter_id={self.renter.pk}')
        self.assertNotContains(self.owner_client.get(reverse('dashboard')), notice_url)

        sent = self.renter_client.post(reverse('send_message', args=[self.listing.pk]), {
            'receiver_id': self.owner.pk, 'message': 'Is Friday available?',
        })
        self.assertTrue(sent.json()['success'])
        conversation = self.owner_client.get(chat_url, {'renter_id': self.renter.pk})
        self.assertContains(conversation, 'Is Friday available?')
        self.assertTrue(ChatMessage.objects.get().is_read)

    def test_owner_replies_to_a_listing_comment(self):
        comment_url = reverse('add_comment', args=[self.listing.pk])
        self.renter_client.post(comment_url, {'content': 'Can I visit?'})
        parent = Comment.objects.get()
        self.owner_client.post(comment_url, {'content': 'Yes', 'parent_id': parent.pk})
        self.assertEqual(parent.replies.get().listing, self.listing)

    def test_notification_recipients_read_state_and_history(self):
        url = reverse('add_comment', args=[self.listing.pk])
        self.renter_client.post(url, {'content': 'Visit on Friday?'})
        parent = Comment.objects.get()
        self.owner_client.post(url, {'content': 'Friday works', 'parent_id': parent.pk})
        reply = parent.replies.get()
        self.renter_client.post(url, {'content': 'My own reply', 'parent_id': parent.pk})
        self.renter_client.post(reverse('show_interest', args=[self.listing.pk]))
        owner_page = self.owner_client.get(reverse('notifications'))
        self.assertEqual(owner_page.context['unread_notifications'], 2)
        self.assertEqual([row['kind'] for row in owner_page.context['notices']], ['interest', 'comment'])
        reply_url = reverse('open_notification', args=['comment', reply.pk])
        self.assertEqual(self.owner_client.post(reply_url).status_code, 404)
        self.assertContains(self.renter_client.get(reverse('dashboard')), reply_url)
        renter_page = self.renter_client.get(reverse('notifications'))
        self.assertEqual(renter_page.context['unread_notifications'], 1)
        self.assertNotContains(renter_page, 'My own reply')
        self.assertRedirects(self.owner_client.post(reverse('mark_notifications_read')), reverse('notifications'))
        activity = reverse('inbox_activity')
        self.assertEqual(self.owner_client.get(activity).json()['unread_notifications'], 0)
        self.assertEqual(self.renter_client.get(activity).json()['unread_notifications'], 1)
        opened = self.renter_client.post(reply_url)
        self.assertRedirects(opened, f'{self.listing.get_absolute_url()}#comment-{reply.pk}')
        self.assertNotIn(reply_url, self.renter_client.get(activity, {'panel': 'dashboard'}).json()['html'])
        self.assertContains(self.renter_client.get(reverse('notifications')), reply_url)
        self.assertContains(self.owner_client.get(reverse('notifications')), 'Visit on Friday?')

    def test_notification_window(self):
        now = timezone.now()
        for days in (19, 21):
            comment = Comment.objects.create(author=self.renter, listing=self.listing, content=f'{days} days old')
            Comment.objects.filter(pk=comment.pk).update(created_at=now - timedelta(days=days))
        page = self.owner_client.get(reverse('notifications'))
        self.assertContains(page, '19 days old')
        self.assertNotContains(page, '21 days old')
        self.assertEqual(page.context['unread_notifications'], 1)
        self.owner_client.post(reverse('mark_notifications_read'))
        self.assertFalse(Comment.objects.get(content='21 days old').is_read)

    def test_inboxes_are_for_owners_and_renters(self):
        admin = User.objects.create_user('inbox-admin')
        UserProfile.objects.create(user=admin, user_type='admin')
        for name in ('chats', 'notifications', 'inbox_activity'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 302)
        self.client.force_login(admin)
        for name in ('chats', 'notifications', 'inbox_activity'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        self.assertNotContains(self.client.get(reverse('dashboard')), 'id="chat-count"')

    def test_renter_report_appears_on_admin_dashboard(self):
        report_url = reverse('report_listing', args=[self.listing.pk])
        response = self.renter_client.post(report_url, {'reason': 'Review this ad'})
        self.assertTrue(response.json()['success'])
        self.assertEqual(Report.objects.get().listing, self.listing)

        admin = User.objects.create_user('workflow-admin')
        UserProfile.objects.create(user=admin, user_type='admin')
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse('dashboard')), 'Review this ad')

    def test_admin_resolves_report_from_dashboard(self):
        admin = User.objects.create_user('report-admin')
        UserProfile.objects.create(user=admin, user_type='admin')
        self.client.force_login(admin)
        report = Report.objects.create(listing=self.listing, reporter=self.renter, reason='Check this listing')
        url = reverse('resolve_report', args=[report.pk])
        self.assertContains(self.client.get(reverse('dashboard')), f'action="{url}"')

        page = self.client.post(url, follow=True)
        self.assertRedirects(page, reverse('dashboard'))
        self.assertNotContains(page, report.reason)
        self.assertEqual(page.context['pending_reports'], 0)
        report.refresh_from_db()
        self.assertTrue(report.is_resolved)
        self.assertTrue(HouseListing.objects.filter(pk=self.listing.pk).exists())

    def test_admin_deactivates_and_reactivates_account(self):
        admin = User.objects.create_user('account-admin')
        UserProfile.objects.create(user=admin, user_type='admin')
        self.client.force_login(admin)
        url = reverse('toggle_user_status', args=[self.renter.pk])
        self.assertContains(self.client.get(reverse('dashboard')), f'action="{url}"')

        for action, active in [('deactivate', False), ('deactivate', False), ('activate', True)]:
            with self.subTest(action=action):
                response = self.client.post(url, {'action': action})
                self.assertRedirects(response, reverse('dashboard'))
                self.renter.refresh_from_db()
                self.assertEqual(self.renter.is_active, active)

    def test_moderation_actions_require_admin_profile(self):
        report = Report.objects.create(listing=self.listing, reporter=self.renter, reason='Review')
        for client in (self.renter_client, self.owner_client):
            self.assertRedirects(client.post(reverse('resolve_report', args=[report.pk])), reverse('home'))
            self.assertRedirects(client.post(reverse('toggle_user_status', args=[self.owner.pk]),
                                             {'action': 'deactivate'}), reverse('home'))
        report.refresh_from_db()
        self.owner.refresh_from_db()
        self.assertFalse(report.is_resolved)
        self.assertTrue(self.owner.is_active)

    def test_listing_status_controls_visibility_on_homepage(self):
        status_url = reverse('update_listing_status', args=[self.listing.pk])
        self.owner_client.post(status_url, {'status': 'booked'})
        self.assertNotContains(self.renter_client.get(reverse('home')), self.listing.title)
        self.owner_client.post(status_url, {'status': 'available'})
        self.assertContains(self.renter_client.get(reverse('home')), self.listing.title)

    def make_home(self, title, **changes):
        fields = {'owner': self.owner, 'area': 'Banani', 'house_type': 'family', 'rent': 18000, 'bedrooms': 3}
        fields.update(changes)
        return HouseListing.objects.create(title=title, **fields)

    def test_similar_homes_rank_area_price_and_bedrooms(self):
        self.listing.bedrooms = 3
        self.listing.save(update_fields=['bedrooms'])
        self.make_home('Elsewhere', area='Mirpur')
        self.make_home('Outside rent range', rent=22000)
        self.make_home('Unknown bedrooms', bedrooms=None)
        smaller = self.make_home('Two bedrooms', bedrooms=2)
        upper_limit = self.make_home('Upper budget', area='BANANI', rent=21600)
        closest = self.make_home('Closest match', rent=16000)

        page = self.renter_client.get(self.listing.get_absolute_url())
        self.assertEqual(list(page.context['similar_homes']), [closest, upper_limit, smaller])
        self.assertContains(page, f'href="{closest.get_absolute_url()}"')
        self.assertContains(page, '৳2,000 less')

    def test_similar_homes_follow_availability_and_report_status(self):
        self.make_home('Booked', status='booked')
        self.make_home('Flagged', is_reported=True)
        self.make_home('Different tenant type', house_type='bachelor_female')
        reported = self.make_home('Pending review')
        report = Report.objects.create(listing=reported, reporter=self.renter, reason='Check')
        url = self.listing.get_absolute_url()
        self.assertNotContains(self.renter_client.get(url), 'Similar homes')

        report.is_resolved = True
        report.save(update_fields=['is_resolved'])
        self.assertEqual(list(self.renter_client.get(url).context['similar_homes']), [reported])
        self.owner_client.post(reverse('update_listing_status', args=[reported.pk]), {'status': 'booked'})
        self.assertNotContains(self.renter_client.get(url), 'Similar homes')

    def test_similar_homes_without_reference_bedrooms_use_rent_and_stable_ties(self):
        first = self.make_home('Mirpur option one', area='Mirpur', bedrooms=None)
        second = self.make_home('Mirpur option two', area='Mirpur')
        third = self.make_home('Mirpur option three', area='Mirpur', rent=18001)
        page = self.renter_client.get(self.listing.get_absolute_url())
        self.assertEqual(list(page.context['similar_homes']), [first, second, third])
        self.assertContains(page, 'Same rent')
        self.assertNotContains(page, 'None bedrooms')

    def test_similar_homes_only_appear_for_renters(self):
        self.make_home('Recommended home')
        url = self.listing.get_absolute_url()
        self.assertContains(self.renter_client.get(url), 'Similar homes')
        self.assertNotContains(self.owner_client.get(url), 'Similar homes')
        self.assertNotContains(self.client.get(url), 'Similar homes')
        admin = User.objects.create_user('similar-homes-admin')
        UserProfile.objects.create(user=admin, user_type='admin')
        self.client.force_login(admin)
        self.assertNotContains(self.client.get(url), 'Similar homes')
