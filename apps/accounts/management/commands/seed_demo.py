from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.announcements.models import Announcement, AnnouncementRead
from apps.buildings.models import Building, Unit, UnitResident
from apps.financials.models import BillingPeriod, BuildingWallet, UserWallet
from apps.messenger.models import Conversation, Message
from apps.polls.models import Poll, PollOption, Vote
from apps.reservations.models import Amenity, AmenitySession, Reservation
from apps.service_requests.models import ServiceRequest, WorkReport


PASSWORD = "Test1234!"


class Command(BaseCommand):
    help = "Seed an extended demo dataset. Safe to run repeatedly."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        now = timezone.now()
        today = now.date()

        def make_user(
            username,
            role,
            first_name,
            last_name,
            approval_status=None,
        ):
            user = User.objects.filter(username=username).first()
            if user is None:
                user = User(
                    username=username,
                    email=f"{username}@example.com",
                )

            user.first_name = first_name
            user.last_name = last_name
            user.email = f"{username}@example.com"
            user.role = role
            user.is_active = True
            user.is_staff = False
            user.is_superuser = False

            if role == User.Role.MANAGER:
                user.manager_approval_status = (
                    approval_status
                    or User.ManagerApprovalStatus.APPROVED
                )
            else:
                user.manager_approval_status = None
                user.manager_reviewed_at = None

            user.set_password(PASSWORD)
            user.save()
            return user

        manager1 = make_user(
            "demo_manager1",
            User.Role.MANAGER,
            "Mona",
            "Karimi",
        )
        manager2 = make_user(
            "demo_manager2",
            User.Role.MANAGER,
            "Reza",
            "Moradi",
        )
        make_user(
            "demo_manager_pending",
            User.Role.MANAGER,
            "Pending",
            "Manager",
            User.ManagerApprovalStatus.PENDING,
        )
        make_user(
            "demo_manager_rejected",
            User.Role.MANAGER,
            "Rejected",
            "Manager",
            User.ManagerApprovalStatus.REJECTED,
        )

        workers = [
            make_user(
                f"demo_worker{number}",
                User.Role.SERVICE_WORKER,
                "Worker",
                str(number),
            )
            for number in range(1, 4)
        ]
        residents = [
            make_user(
                f"demo_resident{number}",
                User.Role.RESIDENT,
                "Resident",
                str(number),
            )
            for number in range(1, 11)
        ]

        for user in [manager1, manager2, *residents]:
            UserWallet.objects.get_or_create(
                user=user,
                defaults={"balance": Decimal("500000.00")},
            )

        building1, _ = Building.objects.get_or_create(
            name="Demo Tower A",
            defaults={
                "address": "Demo Street 1, Tehran",
                "postal_code": "1111111111",
                "manager": manager1,
                "total_floors": 3,
                "total_units": 6,
                "status": Building.Status.ACTIVE,
            },
        )
        building2, _ = Building.objects.get_or_create(
            name="Demo Tower B",
            defaults={
                "address": "Demo Street 2, Tehran",
                "postal_code": "2222222222",
                "manager": manager2,
                "total_floors": 2,
                "total_units": 4,
                "status": Building.Status.ACTIVE,
            },
        )

        unit_specs = (
            (building1, "101", 1, "82.00", residents[0]),
            (building1, "102", 1, "90.00", residents[1]),
            (building1, "201", 2, "85.00", residents[2]),
            (building1, "202", 2, "95.00", residents[3]),
            (building1, "301", 3, "100.00", residents[4]),
            (building1, "302", 3, "110.00", residents[5]),
            (building2, "101", 1, "75.00", residents[6]),
            (building2, "102", 1, "80.00", residents[7]),
            (building2, "201", 2, "88.00", residents[8]),
            (building2, "202", 2, "92.00", residents[9]),
        )
        units = {}
        for building, unit_number, floor, area, resident in unit_specs:
            unit, _ = Unit.objects.get_or_create(
                building=building,
                unit_number=unit_number,
                defaults={
                    "floor_number": floor,
                    "area_square_meters": Decimal(area),
                    "occupancy_status": Unit.OccupancyStatus.OCCUPIED,
                },
            )
            UnitResident.objects.get_or_create(
                unit=unit,
                resident=resident,
                defaults={
                    "is_primary": True,
                    "moved_in_at": today,
                },
            )
            units[(building.id, unit_number)] = unit

        month_start = today.replace(day=1)
        month_end = (
            (month_start.replace(day=28) + timedelta(days=4))
            .replace(day=1)
            - timedelta(days=1)
        )
        for building in (building1, building2):
            if not BillingPeriod.objects.filter(
                building=building,
                status=BillingPeriod.Status.NEXT,
            ).exists():
                BillingPeriod.objects.get_or_create(
                    building=building,
                    starts_on=month_start,
                    ends_on=month_end,
                    defaults={
                        "label": today.strftime("%Y-%m"),
                        "status": BillingPeriod.Status.NEXT,
                    },
                )

        BuildingWallet.objects.get_or_create(
            building=building1,
            defaults={"balance": Decimal("5000000.00")},
        )
        BuildingWallet.objects.get_or_create(
            building=building2,
            defaults={"balance": Decimal("3000000.00")},
        )

        amenity_specs = (
            (building1, "Conference Room", "Shared conference room", 12),
            (building1, "Swimming Pool", "Indoor swimming pool", 20),
            (building1, "Gym", "Residents gym", 15),
            (building2, "Conference Room", "Shared meeting room", 10),
            (building2, "Rooftop", "Rooftop gathering space", 25),
        )
        amenities = {}
        for building, name, description, capacity in amenity_specs:
            amenity, _ = Amenity.objects.get_or_create(
                building=building,
                name=name,
                defaults={
                    "description": description,
                    "capacity": capacity,
                    "status": Amenity.Status.ACTIVE,
                },
            )
            amenities[(building.id, name)] = amenity

        sessions = {}
        for amenity in amenities.values():
            for offset in (1, 2):
                start = (now + timedelta(days=offset)).replace(
                    hour=10,
                    minute=0,
                    second=0,
                    microsecond=0,
                )
                session, _ = AmenitySession.objects.get_or_create(
                    amenity=amenity,
                    start_time=start,
                    end_time=start + timedelta(hours=2),
                    defaults={"status": AmenitySession.Status.ACTIVE},
                )
                sessions[(amenity.id, offset)] = session

        reservation_specs = (
            (building1, "Conference Room", residents[0], 1),
            (building1, "Swimming Pool", residents[1], 1),
            (building1, "Gym", residents[2], 2),
            (building2, "Conference Room", residents[6], 1),
            (building2, "Rooftop", residents[7], 2),
        )
        for building, amenity_name, resident, offset in reservation_specs:
            amenity = amenities[(building.id, amenity_name)]
            session = sessions[(amenity.id, offset)]
            Reservation.objects.get_or_create(
                session=session,
                user=resident,
                defaults={
                    "amenity": amenity,
                    "start_time": session.start_time,
                    "end_time": session.end_time,
                    "status": Reservation.Status.CONFIRMED,
                },
            )

        announcement_specs = (
            (
                building1,
                "Water interruption notice",
                "Building water will be unavailable tomorrow from 10:00 to 12:00.",
            ),
            (
                building1,
                "Monthly residents meeting",
                "The monthly residents meeting will be held in the conference room.",
            ),
            (
                building2,
                "Elevator maintenance",
                "The elevator will be inspected this weekend.",
            ),
            (
                building2,
                "Rooftop usage rules",
                "Please observe quiet hours when using the rooftop.",
            ),
        )
        announcements = {}
        for building, title, content in announcement_specs:
            announcement, _ = Announcement.objects.get_or_create(
                building=building,
                title=title,
                defaults={
                    "author": building.manager,
                    "content": content,
                    "status": Announcement.Status.PUBLISHED,
                    "published_at": now,
                },
            )
            announcements[(building.id, title)] = announcement

        announcement_reads = (
            (building1, "Water interruption notice", residents[0]),
            (building1, "Water interruption notice", residents[1]),
            (building2, "Elevator maintenance", residents[6]),
        )
        for building, title, resident in announcement_reads:
            AnnouncementRead.objects.get_or_create(
                announcement=announcements[(building.id, title)],
                resident=resident,
            )

        poll_specs = (
            (
                building1,
                "What color should the corridor be?",
                "Select the preferred corridor color.",
                True,
                Poll.Status.OPEN,
                ("White", "Cream", "Light gray"),
            ),
            (
                building1,
                "Should shared internet be purchased?",
                "Vote on purchasing a shared internet service.",
                False,
                Poll.Status.OPEN,
                ("Yes", "No"),
            ),
            (
                building2,
                "Should a water pump be installed?",
                "Vote on installing a shared water pump.",
                False,
                Poll.Status.OPEN,
                ("Yes", "No"),
            ),
            (
                building2,
                "What should the quiet hour start time be?",
                "Select the preferred quiet hour.",
                True,
                Poll.Status.CLOSED,
                ("10 PM", "11 PM", "12 AM"),
            ),
        )
        polls = {}
        options_by_poll = {}
        for building, question, description, has_text_box, status, texts in poll_specs:
            poll, _ = Poll.objects.get_or_create(
                building=building,
                question=question,
                defaults={
                    "description": description,
                    "has_text_box": has_text_box,
                    "status": status,
                },
            )
            polls[question] = poll
            options_by_poll[question] = {
                text: PollOption.objects.get_or_create(
                    poll=poll,
                    text=text,
                )[0]
                for text in texts
            }

        vote_specs = (
            (
                "What color should the corridor be?",
                "White",
                residents[0],
                "White looks cleaner.",
            ),
            (
                "What color should the corridor be?",
                "Cream",
                residents[1],
                "",
            ),
            (
                "Should shared internet be purchased?",
                "Yes",
                residents[2],
                "",
            ),
            (
                "Should a water pump be installed?",
                "Yes",
                residents[6],
                "",
            ),
            (
                "Should a water pump be installed?",
                "No",
                residents[7],
                "",
            ),
            (
                "What should the quiet hour start time be?",
                "11 PM",
                residents[8],
                "11 PM is reasonable.",
            ),
        )
        for question, option_text, resident, text_response in vote_specs:
            Vote.objects.get_or_create(
                poll=polls[question],
                voter=resident,
                defaults={
                    "option": options_by_poll[question][option_text],
                    "text_response": text_response,
                },
            )

        service_request_specs = (
            (
                "Kitchen pipe leakage",
                "Water is leaking under the kitchen sink.",
                residents[0],
                building1,
                units[(building1.id, "101")],
                None,
                ServiceRequest.Status.PENDING,
            ),
            (
                "Broken hallway light",
                "The hallway light near unit 102 is broken.",
                residents[1],
                building1,
                units[(building1.id, "102")],
                workers[0],
                ServiceRequest.Status.ASSIGNED,
            ),
            (
                "Heating system inspection",
                "The unit heating system needs inspection.",
                residents[6],
                building2,
                units[(building2.id, "101")],
                workers[1],
                ServiceRequest.Status.IN_PROGRESS,
            ),
            (
                "Bathroom faucet replacement",
                "The bathroom faucet has been replaced.",
                residents[7],
                building2,
                units[(building2.id, "102")],
                workers[2],
                ServiceRequest.Status.COMPLETED,
            ),
        )
        service_requests = {}
        for title, description, resident, building, unit, worker, status in service_request_specs:
            assigned = status != ServiceRequest.Status.PENDING
            completed = status == ServiceRequest.Status.COMPLETED
            request_record, _ = ServiceRequest.objects.get_or_create(
                title=title,
                resident=resident,
                building=building,
                defaults={
                    "description": description,
                    "unit": unit,
                    "assigned_worker": worker if assigned else None,
                    "assigned_by": building.manager if assigned else None,
                    "status": status,
                    "assigned_at": now - timedelta(days=1) if assigned else None,
                    "completed_at": now if completed else None,
                },
            )
            service_requests[title] = request_record

        WorkReport.objects.get_or_create(
            service_request=service_requests["Heating system inspection"],
            defaults={
                "worker": workers[1],
                "amount": Decimal("850000.00"),
                "description": "Heating system inspected; replacement part is required.",
                "status": WorkReport.Status.IN_PROGRESS,
                "submitted_at": now,
            },
        )
        WorkReport.objects.get_or_create(
            service_request=service_requests["Bathroom faucet replacement"],
            defaults={
                "worker": workers[2],
                "amount": Decimal("450000.00"),
                "description": "Old faucet removed and new faucet installed.",
                "status": WorkReport.Status.DONE,
                "submitted_at": now,
                "closed_at": now,
                "closed_by": manager2,
            },
        )

        conversation_specs = (
            (manager1, residents[0]),
            (manager1, workers[0]),
            (manager2, residents[6]),
        )
        conversations = {}
        for participant_a, participant_b in conversation_specs:
            first_id, second_id = sorted((participant_a.id, participant_b.id))
            conversation, _ = Conversation.objects.get_or_create(
                participant_one_id=first_id,
                participant_two_id=second_id,
            )
            conversations[frozenset((participant_a.id, participant_b.id))] = conversation

        message_specs = (
            (
                manager1,
                residents[0],
                residents[0],
                "Hello, I submitted a maintenance request.",
                True,
            ),
            (
                manager1,
                residents[0],
                manager1,
                "Thank you. We will review it shortly.",
                False,
            ),
            (
                manager1,
                workers[0],
                manager1,
                "Please check the hallway light.",
                False,
            ),
            (
                manager2,
                residents[6],
                residents[6],
                "When will the heating inspection be completed?",
                False,
            ),
        )
        for participant_a, participant_b, sender, text, is_read in message_specs:
            conversation = conversations[
                frozenset((participant_a.id, participant_b.id))
            ]
            Message.objects.get_or_create(
                conversation=conversation,
                sender=sender,
                text=text,
                defaults={"is_read": is_read},
            )

        self.stdout.write(self.style.SUCCESS("Extended demo data is ready."))
        self.stdout.write("Users: 4 managers, 3 workers, 10 residents")
        self.stdout.write("Buildings: Demo Tower A, Demo Tower B")
        self.stdout.write(f"Password for every demo user: {PASSWORD}")
