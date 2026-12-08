from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import UserProfile
from chat.models import ChatMessage
from .models import Comment, HouseListing, Interest, Report


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class RentalWorkflowTests(TestCase):
    def register(self, role):
        client = Client()
        response = client.post(reverse('register'), {
            'user_type': role, 'username': 'workflow-' + role, 'first_name': role,
            'last_name': 'Test', 'email': role + '@example.test',
            'password1': 'workflow-test-password', 'password2': 'workflow-test-password',
        }, follow=True)
        self.assertTemplateUsed(response, f'dashboard/{role}.html')
        return client, User.objects.get(username='workflow-' + role)

    def test_owner_and_renter_journey(self):
        owner_client, owner = self.register('owner')
        renter_client, renter = self.register('renter')
        response = owner_client.post(reverse('create_listing'), {
            'title': 'Workflow flat', 'area': 'Uttara', 'address': 'Road 4',
            'description': 'Sunny flat', 'house_type': 'family', 'rent': '20000',
            'bedrooms': 3, 'contact_phone': '12345', 'contact_email': owner.email,
            'images': SimpleUploadedFile('flat.gif', b'GIF89a', content_type='image/gif'),
        })
        self.assertRedirects(response, reverse('dashboard'))
        listing = HouseListing.objects.get(owner=owner)
        image = listing.images.get().image
        self.assertTrue(image.storage.exists(image.name))
        search = renter_client.get(reverse('home'), {
            'query': 'Uttara', 'house_type': 'family', 'min_rent': 19000, 'max_rent': 22000,
        })
        self.assertContains(search, listing.title)
        self.assertContains(renter_client.get(listing.get_absolute_url()), 'Sunny flat')

        def url(name):
            return reverse(name, args=[listing.pk])

        self.assertTrue(renter_client.post(url('save_listing')).json()['saved'])
        self.assertContains(renter_client.get(reverse('dashboard')), listing.title)
        self.assertFalse(renter_client.post(url('save_listing')).json()['saved'])
        self.assertTrue(renter_client.post(url('show_interest')).json()['success'])
        self.assertFalse(renter_client.post(url('show_interest')).json()['success'])
        self.assertEqual(Interest.objects.get().renter, renter)
        self.assertContains(owner_client.get(reverse('dashboard')), url('chat_view'))

        renter_client.post(url('add_comment'), {'content': 'Can I visit?'})
        parent = Comment.objects.get()
        owner_client.post(url('add_comment'), {'content': 'Yes', 'parent_id': parent.pk})
        self.assertEqual(parent.replies.get().listing, listing)
        self.assertTrue(renter_client.post(url('send_message'), {
            'receiver_id': owner.pk, 'message': 'Is Friday available?',
        }).json()['success'])
        self.assertContains(owner_client.get(url('chat_view'), {'renter_id': renter.pk}),
                            'Is Friday available?')
        self.assertTrue(ChatMessage.objects.get().is_read)
        self.assertTrue(renter_client.post(url('report_listing'), {'reason': 'Review this ad'}).json()['success'])
        self.assertEqual(Report.objects.get().listing, listing)

        admin = User.objects.create_user('workflow-admin')
        UserProfile.objects.create(user=admin, user_type='admin')
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse('dashboard')), 'Review this ad')

        owner_client.post(url('update_listing_status'), {'status': 'booked'})
        self.assertNotContains(renter_client.get(reverse('home')), listing.title)
        owner_client.post(url('update_listing_status'), {'status': 'available'})
        self.assertContains(renter_client.get(reverse('home')), listing.title)
        renter_client.post(reverse('logout'))
        self.assertEqual(renter_client.get(reverse('dashboard')).status_code, 302)
        self.assertRedirects(renter_client.post(reverse('login'), {
            'username': renter.username, 'password': 'workflow-test-password',
        }), reverse('dashboard'))
