from uuid import uuid4

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import UserProfile
from listings.models import HouseListing
from .models import ChatMessage


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class ListingChatTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user('chat-owner')
        cls.renter = User.objects.create_user('chat-renter')
        cls.neighbour = User.objects.create_user('another-renter')
        for user, role in [(cls.owner, 'owner'), (cls.renter, 'renter'), (cls.neighbour, 'renter')]:
            UserProfile.objects.create(user=user, user_type=role)
        cls.home = HouseListing.objects.create(owner=cls.owner, title='Flat', rent=20000)
        cls.chat = reverse('chat_view', args=[cls.home.pk])
        cls.send = reverse('send_message', args=[cls.home.pk])

    def test_retries_store_one_message_and_new_sends_can_repeat_text(self):
        self.client.force_login(self.renter)
        body = {'receiver_id': self.owner.pk, 'message': 'Hi', 'client_id': str(uuid4())}
        for _ in range(2):
            self.assertTrue(self.client.post(self.send, body).json()['success'])
        self.assertEqual(ChatMessage.objects.count(), 1)
        self.assertEqual(self.client.post(self.send, dict(body, message='Changed')).status_code, 409)
        self.client.post(self.send, dict(body, client_id=str(uuid4())))
        self.assertEqual(ChatMessage.objects.count(), 2)

    def test_chat_history_and_incremental_updates_are_scoped_to_the_conversation(self):
        self.client.force_login(self.renter)
        first = ChatMessage.objects.create(sender=self.renter, receiver=self.owner, listing=self.home, message='First')
        page = self.client.get(self.chat)
        self.assertContains(page, 'First', count=1)
        self.assertNotContains(page, 'ChatMessage object')
        second = ChatMessage.objects.create(sender=self.owner, receiver=self.renter, listing=self.home, message='<Next>')
        unrelated = ChatMessage.objects.create(sender=self.owner, receiver=self.neighbour, listing=self.home, message='Other')
        fragment = self.client.get(self.chat, {'after': first.pk}).json()['html']
        self.assertIn('&lt;Next&gt;', fragment)
        self.assertNotIn('First', fragment)
        self.assertNotIn('Other', fragment)
        self.assertFalse(self.client.get(self.chat, {'after': second.pk}).json()['html'].strip())
        second.refresh_from_db()
        unrelated.refresh_from_db()
        self.assertTrue(second.is_read)
        self.assertFalse(unrelated.is_read)

    def test_owner_dashboard_lists_direct_conversations_without_interest(self):
        self.client.force_login(self.owner)
        dashboard = reverse('dashboard')
        inbox = reverse('chats')
        self.assertContains(self.client.get(inbox), 'No conversations yet')
        self.assertNotContains(self.client.get(dashboard), 'id="new-messages"')
        for renter in (self.renter, self.neighbour):
            ChatMessage.objects.create(sender=renter, receiver=self.owner, listing=self.home, message='Hi')
        ChatMessage.objects.create(sender=self.owner, receiver=self.renter, listing=self.home, message='Hello')
        page = self.client.get(dashboard)
        for renter in (self.renter, self.neighbour):
            self.assertContains(page, f'{self.chat}?renter_id={renter.pk}', count=1)
        self.assertEqual(page.context['unread_chats'], 2)
        self.assertContains(self.client.get(inbox), 'Hello')
        self.client.get(self.chat, {'renter_id': self.renter.pk})
        page = self.client.get(dashboard)
        self.assertNotContains(page, f'{self.chat}?renter_id={self.renter.pk}')
        self.assertEqual(page.context['unread_chats'], 1)
        self.assertContains(self.client.get(inbox), f'{self.chat}?renter_id={self.renter.pk}')
        self.assertTrue(self.client.post(self.send, {'receiver_id': self.renter.pk, 'message': 'Welcome'}).json()['success'])

    def test_renter_inbox_groups_by_listing_and_counts_individual_messages(self):
        other = HouseListing.objects.create(owner=self.owner, title='Second flat', rent=10000)
        for listing in (self.home, other, self.home):
            ChatMessage.objects.create(sender=self.owner, receiver=self.renter, listing=listing, message=listing.title)
        ChatMessage.objects.create(sender=self.neighbour, receiver=self.owner, listing=other, message='Private message')
        self.client.force_login(self.renter)
        page = self.client.get(reverse('chats'))
        self.assertNotContains(page, 'Private message')
        self.assertEqual(page.context['unread_chats'], 3)
        self.assertEqual([chat['unread'] for chat in page.context['chats']], [2, 1])
        self.client.get(self.chat)
        data = self.client.get(reverse('inbox_activity'), {'panel': 'dashboard'}).json()
        self.assertEqual(data['unread_chats'], 1)
        self.assertNotIn(f'href="{self.chat}"', data['html'])
        self.assertIn(reverse('chat_view', args=[other.pk]), data['html'])

    def test_renter_can_only_send_to_listing_owner(self):
        self.client.force_login(self.renter)
        response = self.client.post(self.send, {'receiver_id': self.neighbour.pk, 'message': 'Hello'})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ChatMessage.objects.exists())
