from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from user.models import MedicineDonation, MedicineRequest
from .models import PalliativeUnit


class UnitDashboardInventoryHealthTests(TestCase):
	def setUp(self):
		user_model = get_user_model()
		self.unit_user = user_model.objects.create_user(
			username='test-unit',
			email='unit@example.com',
			password='test-password',
			role='unit',
		)
		self.unit = PalliativeUnit.objects.create(
			user=self.unit_user,
			name='Test Unit',
			email='unit@example.com',
			phone='1234567890',
			location_name='Test Location',
			license_number='TEST-123',
			license_file='licenses/test.pdf',
			is_verified=True,
		)
		self.donor = user_model.objects.create_user(
			username='test-donor',
			email='donor@example.com',
			password='test-password',
			role='user',
		)
		self.client.force_login(self.unit_user)

	def create_collected_donation(self, *, quantity, expiry_date):
		return MedicineDonation.objects.create(
			donor=self.donor,
			unit=self.unit,
			medicine_name='Test medicine',
			medicine_image='medicine_images/test.jpg',
			expiry_date=expiry_date,
			quantity=quantity,
			pickup_location='Test Location',
			status='collected',
		)

	def test_inventory_health_uses_available_unexpired_quantity(self):
		active_donation = self.create_collected_donation(
			quantity=10,
			expiry_date=timezone.localdate() + timedelta(days=30),
		)
		self.create_collected_donation(
			quantity=5,
			expiry_date=timezone.localdate() - timedelta(days=1),
		)
		requester = get_user_model().objects.create_user(
			username='test-requester',
			email='requester@example.com',
			password='test-password',
			role='user',
		)
		MedicineRequest.objects.create(
			requester=requester,
			donation=active_donation,
			unit=self.unit,
			quantity=2,
			status='approved',
		)

		response = self.client.get(reverse('unit_dashboard'))

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['inventory_health'], 53)

	def test_inventory_health_is_zero_when_there_is_no_stock(self):
		response = self.client.get(reverse('unit_dashboard'))

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['inventory_health'], 0)
