from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from unit.models import PalliativeUnit
from user.models import MedicineDonation, MedicineRequest

User = get_user_model()


class UserRegistrationTests(TestCase):
    def test_duplicate_username_returns_error_instead_of_integrity_error(self):
        User.objects.create_user(
            username='existinguser',
            email='existing@example.com',
            password='ValidPassword123!',
        )
        response = self.client.post(
            reverse('register_user'),
            {
                'username': 'existinguser',
                'email': 'new@example.com',
                'password': 'ValidPassword123!',
                'phone': '1234567890',
                'full_name': 'New User',
                'blood_group': 'O+',
                'location_name': 'City',
                'latitude': '',
                'longitude': '',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Username already exists')

    def test_case_insensitive_email_uniqueness(self):
        User.objects.create_user(
            username='userone',
            email='test@example.com',
            password='ValidPassword123!',
        )
        response = self.client.post(
            reverse('register_user'),
            {
                'username': 'usertwo',
                'email': 'TEST@EXAMPLE.COM',
                'password': 'ValidPassword123!',
                'phone': '1234567890',
                'full_name': 'User Two',
                'blood_group': 'A+',
                'location_name': 'City',
                'latitude': '',
                'longitude': '',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Email already exists')

    def test_empty_latitude_and_longitude_does_not_raise_value_error(self):
        response = self.client.post(
            reverse('register_user'),
            {
                'username': 'validuser',
                'email': 'valid@example.com',
                'password': 'ValidPassword123!',
                'phone': '1234567890',
                'full_name': 'Valid User',
                'blood_group': 'B+',
                'location_name': 'City',
                'latitude': '',
                'longitude': '',
            },
        )
        self.assertRedirects(response, reverse('login'))
        created = User.objects.get(username='validuser')
        self.assertIsNone(created.latitude)
        self.assertIsNone(created.longitude)

    def test_validate_password_enforced(self):
        response = self.client.post(
            reverse('register_user'),
            {
                'username': 'weakpassuser',
                'email': 'weak@example.com',
                'password': '123',
                'phone': '1234567890',
                'full_name': 'Weak User',
                'blood_group': 'AB+',
                'location_name': 'City',
                'latitude': '10.5',
                'longitude': '76.2',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'too short')


class ReservationMathsTests(TestCase):
    def setUp(self):
        self.unit_user = User.objects.create_user(
            username='unituser',
            email='unit@example.com',
            password='ValidPassword123!',
            role='unit',
        )
        self.unit = PalliativeUnit.objects.create(
            user=self.unit_user,
            name='Care Unit',
            email='unit@example.com',
            phone='1234567890',
            location_name='Care City',
            license_number='LIC-100',
            license_file='licenses/doc.pdf',
            is_verified=True,
        )
        self.donor = User.objects.create_user(
            username='donoruser',
            email='donor@example.com',
            password='ValidPassword123!',
            role='user',
        )
        self.requester1 = User.objects.create_user(
            username='requester1',
            email='req1@example.com',
            password='ValidPassword123!',
            role='user',
        )
        self.requester2 = User.objects.create_user(
            username='requester2',
            email='req2@example.com',
            password='ValidPassword123!',
            role='user',
        )
        self.donation = MedicineDonation.objects.create(
            donor=self.donor,
            unit=self.unit,
            medicine_name='Paracetamol',
            medicine_image='medicine_images/para.jpg',
            expiry_date=timezone.localdate() + timedelta(days=60),
            quantity=10,
            pickup_location='Donor City',
            status='collected',
        )

    def test_reserved_quantity_sums_quantities_not_count(self):
        MedicineRequest.objects.create(
            requester=self.requester1,
            donation=self.donation,
            unit=self.unit,
            quantity=3,
            status='pending',
        )
        MedicineRequest.objects.create(
            requester=self.requester2,
            donation=self.donation,
            unit=self.unit,
            quantity=4,
            status='approved',
        )

        # Count of requests is 2, but sum of quantity is 7
        self.assertEqual(self.donation.reserved_quantity(), 7)
        self.assertEqual(self.donation.available_quantity(), 3)

    def test_user_dashboard_uses_sum_not_count(self):
        # Donation has quantity 10. Create 2 requests totaling 10.
        MedicineRequest.objects.create(
            requester=self.requester1,
            donation=self.donation,
            unit=self.unit,
            quantity=5,
            status='pending',
        )
        MedicineRequest.objects.create(
            requester=self.requester2,
            donation=self.donation,
            unit=self.unit,
            quantity=5,
            status='approved',
        )
        self.client.force_login(self.requester1)
        response = self.client.get(reverse('user_dashboard'))
        self.assertEqual(response.status_code, 200)
        # Because reserved (10) == quantity (10), it should NOT be in available_medicines
        self.assertNotIn(self.donation, response.context['available_medicines'])


class RequestMedicineTests(TestCase):
    def setUp(self):
        self.unit_user = User.objects.create_user(
            username='unituser2',
            email='unit2@example.com',
            password='ValidPassword123!',
            role='unit',
        )
        self.unit = PalliativeUnit.objects.create(
            user=self.unit_user,
            name='Care Unit 2',
            email='unit2@example.com',
            phone='1234567890',
            location_name='Care City 2',
            license_number='LIC-200',
            license_file='licenses/doc2.pdf',
            is_verified=True,
        )
        self.donor = User.objects.create_user(
            username='donoruser2',
            email='donor2@example.com',
            password='ValidPassword123!',
            role='user',
        )
        self.user = User.objects.create_user(
            username='testuser',
            email='testuser@example.com',
            password='ValidPassword123!',
            role='user',
        )
        self.donation = MedicineDonation.objects.create(
            donor=self.donor,
            unit=self.unit,
            medicine_name='Amoxicillin',
            medicine_image='medicine_images/amox.jpg',
            expiry_date=timezone.localdate() + timedelta(days=30),
            quantity=5,
            pickup_location='Donor City',
            status='collected',
        )
        self.client.force_login(self.user)

    def test_request_medicine_respects_available_stock_and_creates_request(self):
        response = self.client.post(
            reverse('request_medicine', kwargs={'donation_id': self.donation.id}),
            {'quantity': 3},
        )
        self.assertRedirects(response, reverse('request_status'))
        self.assertTrue(
            MedicineRequest.objects.filter(
                requester=self.user,
                donation=self.donation,
                quantity=3,
                status='pending',
            ).exists()
        )

    def test_request_medicine_rejects_exceeding_quantity(self):
        response = self.client.post(
            reverse('request_medicine', kwargs={'donation_id': self.donation.id}),
            {'quantity': 6},
        )
        self.assertRedirects(response, reverse('user_dashboard'))
        self.assertFalse(
            MedicineRequest.objects.filter(
                requester=self.user,
                donation=self.donation,
            ).exists()
        )

