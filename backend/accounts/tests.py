import json

from django.contrib.auth.models import User
from django.test import Client, TestCase


class PasswordResetCsrfTests(TestCase):
    def test_authenticated_reset_requires_csrf_token(self):
        user = User.objects.create_user(
            username='test-user',
            email='test@example.com',
            password='old-password-123',
        )
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        payload = json.dumps({
            'username': user.username,
            'email': user.email,
            'new_password': 'new-password-123',
        })

        without_token = client.post(
            '/api/accounts/reset-password/',
            data=payload,
            content_type='application/json',
        )
        self.assertEqual(without_token.status_code, 403)

        token_response = client.get('/api/accounts/csrf/')
        self.assertEqual(token_response.status_code, 200)
        self.assertIn('csrftoken', token_response.cookies)

        with_token = client.post(
            '/api/accounts/reset-password/',
            data=payload,
            content_type='application/json',
            HTTP_X_CSRFTOKEN=token_response.json()['csrfToken'],
        )
        self.assertEqual(with_token.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password('new-password-123'))
