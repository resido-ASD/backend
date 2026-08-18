from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from apps.buildings.admin import BuildingAdmin, UnitAdmin, UnitInline
from apps.buildings.models import Building, Unit


class BuildingAdminTests(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.site = admin.AdminSite()
        self.model_admin = BuildingAdmin(Building, self.site)
        self.request = RequestFactory().get("/admin/buildings/building/")
        self.request.user = self.User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            first_name="System",
            last_name="Admin",
            role=self.User.Role.SERVICE_WORKER,
            password="S3cure!Pass2026",
        )
        self.approved_manager = self.create_manager(
            username="approved_manager",
            status=self.User.ManagerApprovalStatus.APPROVED,
        )
        self.pending_manager = self.create_manager(
            username="pending_manager",
            status=self.User.ManagerApprovalStatus.PENDING,
        )
        self.rejected_manager = self.create_manager(
            username="rejected_manager",
            status=self.User.ManagerApprovalStatus.REJECTED,
        )

    def create_manager(self, *, username, status):
        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name="Building",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            manager_approval_status=status,
            password="S3cure!Pass2026",
        )

    def building_form_data(self, *, manager=None, name="Admin Building"):
        return {
            "name": name,
            "address": "Main Street",
            "postal_code": "1234567890",
            "manager": (manager or self.approved_manager).pk,
            "total_floors": 4,
            "total_units": 8,
            "status": Building.Status.ACTIVE,
        }

    def test_manager_field_lists_only_approved_managers(self):
        form_class = self.model_admin.get_form(self.request)
        manager_ids = set(
            form_class.base_fields["manager"].queryset.values_list(
                "pk",
                flat=True,
            )
        )

        self.assertEqual(manager_ids, {self.approved_manager.pk})
        self.assertNotIn(self.pending_manager.pk, manager_ids)
        self.assertNotIn(self.rejected_manager.pk, manager_ids)

    def test_admin_form_creates_and_edits_building(self):
        form_class = self.model_admin.get_form(self.request)
        create_form = form_class(data=self.building_form_data())

        self.assertTrue(create_form.is_valid(), create_form.errors)
        building = create_form.save()

        edit_form = form_class(
            data=self.building_form_data(name="Edited Building"),
            instance=building,
        )
        self.assertTrue(edit_form.is_valid(), edit_form.errors)
        edited_building = edit_form.save()

        self.assertEqual(edited_building.name, "Edited Building")
        self.assertEqual(edited_building.manager, self.approved_manager)

    def test_admin_form_rejects_unapproved_manager(self):
        form_class = self.model_admin.get_form(self.request)

        for manager in (self.pending_manager, self.rejected_manager):
            form = form_class(
                data=self.building_form_data(manager=manager),
            )
            self.assertFalse(form.is_valid())
            self.assertIn("manager", form.errors)

    def test_building_and_unit_admin_have_required_lists_and_inlines(self):
        unit_admin = UnitAdmin(Unit, self.site)

        self.assertEqual(self.model_admin.inlines, (UnitInline,))
        self.assertIn("manager", self.model_admin.list_display)
        self.assertIn("status", self.model_admin.list_display)
        self.assertIn("unit_number", unit_admin.list_display)
        self.assertIn("occupancy_status", unit_admin.list_display)

    def test_unit_inline_creates_and_edits_unit(self):
        building = Building.objects.create(
            name="Managed Inline Building",
            address="Main Street",
            manager=self.approved_manager,
            total_floors=3,
            total_units=6,
        )
        inline = UnitInline(Building, self.site)
        formset_class = inline.get_formset(self.request, building)
        prefix = formset_class.get_default_prefix()
        management_data = {
            f"{prefix}-TOTAL_FORMS": "1",
            f"{prefix}-MIN_NUM_FORMS": "0",
            f"{prefix}-MAX_NUM_FORMS": "1000",
        }
        create_formset = formset_class(
            instance=building,
            data={
                **management_data,
                f"{prefix}-INITIAL_FORMS": "0",
                f"{prefix}-0-unit_number": "101",
                f"{prefix}-0-floor_number": "1",
                f"{prefix}-0-area_square_meters": "80",
                f"{prefix}-0-occupancy_status": Unit.OccupancyStatus.VACANT,
            },
        )

        self.assertTrue(create_formset.is_valid(), create_formset.errors)
        unit = create_formset.save()[0]

        edit_formset = formset_class(
            instance=building,
            data={
                **management_data,
                f"{prefix}-INITIAL_FORMS": "1",
                f"{prefix}-0-id": str(unit.pk),
                f"{prefix}-0-unit_number": "102",
                f"{prefix}-0-floor_number": "2",
                f"{prefix}-0-area_square_meters": "85",
                f"{prefix}-0-occupancy_status": Unit.OccupancyStatus.MAINTENANCE,
            },
        )

        self.assertTrue(edit_formset.is_valid(), edit_formset.errors)
        edit_formset.save()
        unit.refresh_from_db()

        self.assertEqual(unit.unit_number, "102")
        self.assertEqual(unit.floor_number, 2)
        self.assertEqual(
            unit.occupancy_status,
            Unit.OccupancyStatus.MAINTENANCE,
        )

    def test_unit_inline_validates_number_floor_and_status(self):
        building = Building.objects.create(
            name="Inline Building",
            address="Main Street",
            manager=self.approved_manager,
            total_floors=3,
            total_units=6,
        )
        inline = UnitInline(Building, self.site)
        formset_class = inline.get_formset(self.request, building)
        prefix = formset_class.get_default_prefix()
        formset = formset_class(
            instance=building,
            data={
                f"{prefix}-TOTAL_FORMS": "2",
                f"{prefix}-INITIAL_FORMS": "0",
                f"{prefix}-MIN_NUM_FORMS": "0",
                f"{prefix}-MAX_NUM_FORMS": "1000",
                f"{prefix}-0-unit_number": "101",
                f"{prefix}-0-floor_number": "4",
                f"{prefix}-0-area_square_meters": "80",
                f"{prefix}-0-occupancy_status": Unit.OccupancyStatus.VACANT,
                f"{prefix}-1-unit_number": "101",
                f"{prefix}-1-floor_number": "1",
                f"{prefix}-1-area_square_meters": "70",
                f"{prefix}-1-occupancy_status": "invalid",
            },
        )

        self.assertFalse(formset.is_valid())
        self.assertIn("floor_number", formset.forms[0].errors)
        self.assertIn("occupancy_status", formset.forms[1].errors)
