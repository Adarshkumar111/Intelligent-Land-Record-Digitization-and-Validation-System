from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AuthenticationAndRoleTest(TestCase):
    def setUp(self):
        self.normal_user = User.objects.create_user(
            username='normal_u',
            email='normal_u@example.com',
            password='StrongPass#123',
            role=User.Role.USER,
        )
        self.admin_user = User.objects.create_user(
            username='admin_u',
            email='admin_u@example.com',
            password='AdminPass#123',
            role=User.Role.ADMIN,
            is_staff=True,
            is_superuser=True,
        )

    def test_1_user_registration_creates_normal_user_and_redirects_to_login(self):
        response = self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'Rahul Sharma',
                'username': 'rahul123',
                'email': 'rahul@example.com',
                'password1': 'RahulPass#2026',
                'password2': 'RahulPass#2026',
                'role': 'ADMIN',  # Attempted privilege escalation must be ignored
            },
        )
        self.assertRedirects(response, reverse('accounts:login'))
        created = User.objects.get(username='rahul123')
        self.assertEqual(created.first_name, 'Rahul')
        self.assertEqual(created.last_name, 'Sharma')
        self.assertEqual(created.role, User.Role.USER)
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertNotEqual(created.password, 'RahulPass#2026')
        self.assertTrue(created.check_password('RahulPass#2026'))

    def test_2_duplicate_username_rejected(self):
        response = self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'Duplicate User',
                'username': 'normal_u',
                'email': 'unique_email@example.com',
                'password1': 'StrongPass#123',
                'password2': 'StrongPass#123',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('username', response.context['form'].errors)

    def test_3_duplicate_email_rejected(self):
        response = self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'Duplicate Email',
                'username': 'fresh_user',
                'email': 'NORMAL_U@example.com',
                'password1': 'StrongPass#123',
                'password2': 'StrongPass#123',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('email', response.context['form'].errors)

    def test_4_valid_login_with_username_and_email(self):
        # Normal user login via email
        resp_user = self.client.post(
            reverse('accounts:login'),
            {'identifier': 'normal_u@example.com', 'password': 'StrongPass#123'},
        )
        self.assertRedirects(resp_user, reverse('documents:dashboard'))
        self.client.logout()

        # Admin login via username
        resp_admin = self.client.post(
            reverse('accounts:login'),
            {'identifier': 'admin_u', 'password': 'AdminPass#123'},
        )
        self.assertRedirects(resp_admin, reverse('dashboard:admin_dashboard'))

    def test_5_invalid_login_rejected(self):
        response = self.client.post(
            reverse('accounts:login'),
            {'identifier': 'normal_u', 'password': 'WrongPassword!'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid username/email or password.')
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_6_logout_redirects_to_login(self):
        self.client.force_login(self.normal_user)
        response = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(response, reverse('accounts:login'))
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_7_admin_can_access_admin_pages(self):
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get(reverse('dashboard:admin_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('dashboard:users')).status_code, 200)
        self.assertEqual(self.client.get(reverse('verification:queue')).status_code, 200)

    def test_8_normal_user_blocked_from_admin_pages(self):
        self.client.force_login(self.normal_user)
        for url_name in ('dashboard:admin_dashboard', 'dashboard:users', 'verification:queue'):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 403)
            self.assertTemplateUsed(resp, 'accounts/access_denied.html')
