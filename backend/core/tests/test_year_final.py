from datetime import date, timedelta

import pytest

from core.models import Match, Tournament, TournamentRegistration


@pytest.fixture
def final_tournament(db):
    return Tournament.objects.create(
        name="Итоговый турнир",
        kind=Tournament.Kind.SINGLES,
        gender_type="mixed",
        format=Tournament.Format.YEAR_FINAL,
        status=Tournament.Status.REGISTRATION,
        start_date=date.today() + timedelta(days=30),
        max_players=12,
    )


def make_final_registrations(final_tournament, player_factory):
    men = [player_factory(gender="male") for _ in range(6)]
    women = [player_factory(gender="female") for _ in range(6)]
    for index, player in enumerate(men):
        TournamentRegistration.objects.create(
            tournament=final_tournament,
            player=player,
            status=TournamentRegistration.Status.APPROVED,
            group_name="A" if index < 3 else "B",
            seed=index + 1,
        )
    for index, player in enumerate(women):
        TournamentRegistration.objects.create(
            tournament=final_tournament,
            player=player,
            status=TournamentRegistration.Status.APPROVED,
            group_name="A" if index < 3 else "B",
            seed=index + 1,
        )
    return men, women


@pytest.mark.django_db
class TestYearFinal:
    def test_format_label(self, final_tournament):
        assert final_tournament.get_format_display() == "Итоговый турнир"

    def test_create_final_tournament_sets_mixed_and_twelve_places(self, staff_client):
        response = staff_client.post(
            "/api/tournaments/",
            {
                "name": "Итоговый-2026",
                "kind": "singles",
                "gender_type": "male",
                "format": "year_final",
                "status": "draft",
                "start_date": (date.today() + timedelta(days=30)).isoformat(),
                "max_players": 64,
            },
            format="json",
        )

        assert response.status_code == 201
        data = response.json()
        assert data["gender_type"] == "mixed"
        assert data["max_players"] == 12
        assert data["format"] == "year_final"

    def test_group_assignment_can_be_updated_via_api(
        self, staff_client, final_tournament, player_factory
    ):
        player = player_factory(gender="male")
        registration = TournamentRegistration.objects.create(
            tournament=final_tournament,
            player=player,
            status=TournamentRegistration.Status.APPROVED,
        )

        response = staff_client.patch(
            f"/api/registrations/{registration.id}/",
            {"group_name": "B"},
            format="json",
        )

        assert response.status_code == 200
        assert response.json()["group_name"] == "B"

    def test_empty_structure_has_two_groups_and_semis_without_third_place(
        self, staff_client, final_tournament
    ):
        response = staff_client.post(
            f"/api/tournaments/{final_tournament.id}/generate_bracket/",
            {"allow_empty": True},
            format="json",
        )

        assert response.status_code == 201
        matches = list(Match.objects.filter(tournament=final_tournament))
        group_matches = [m for m in matches if m.bracket == Match.Bracket.GROUP]
        winners = [m for m in matches if m.bracket == Match.Bracket.WINNERS]

        assert len(group_matches) == 12
        assert {(m.gender_type, m.group) for m in group_matches} == {
            ("male", "A"), ("male", "B"),
            ("female", "A"), ("female", "B"),
        }
        assert len(winners) == 6
        assert sum(1 for m in winners if m.round_number == 1) == 4
        assert sum(1 for m in winners if m.round_number == 2) == 2
        assert not any(m.bracket == Match.Bracket.THIRD_PLACE for m in matches)
        assert all(m.player1_id is None and m.player2_id is None for m in matches)

    def test_manual_groups_are_respected(self, staff_client, final_tournament, player_factory):
        men, women = make_final_registrations(final_tournament, player_factory)
        response = staff_client.post(
            f"/api/tournaments/{final_tournament.id}/generate_bracket/",
            {"allow_empty": False},
            format="json",
        )
        assert response.status_code == 201

        group_matches = list(
            Match.objects.filter(
                tournament=final_tournament,
                bracket=Match.Bracket.GROUP,
            )
        )
        assert len(group_matches) == 12
        male_a_ids = {men[i].id for i in range(3)}
        male_b_ids = {men[i].id for i in range(3, 6)}
        for match in group_matches:
            if match.gender_type == "male" and match.group == "A":
                assert {match.player1_id, match.player2_id} <= male_a_ids
            if match.gender_type == "male" and match.group == "B":
                assert {match.player1_id, match.player2_id} <= male_b_ids

    def test_fill_playoff_creates_semis_and_final_for_both_genders(
        self, staff_client, final_tournament, player_factory
    ):
        make_final_registrations(final_tournament, player_factory)
        staff_client.post(
            f"/api/tournaments/{final_tournament.id}/generate_bracket/",
            {"allow_empty": False},
            format="json",
        )
        for match in Match.objects.filter(
            tournament=final_tournament, bracket=Match.Bracket.GROUP
        ):
            match.status = Match.Status.FINISHED
            match.winner = match.player1
            match.set1_home = 6
            match.set1_away = 2
            match.save(update_fields=["status", "winner", "set1_home", "set1_away"])

        response = staff_client.post(
            f"/api/tournaments/{final_tournament.id}/fill_playoff/",
            {},
            format="json",
        )

        assert response.status_code == 200
        for gender in ("male", "female"):
            first_round = Match.objects.filter(
                tournament=final_tournament,
                gender_type=gender,
                bracket=Match.Bracket.WINNERS,
                round_number=1,
            )
            assert first_round.count() == 2
            assert all(match.player1_id and match.player2_id for match in first_round)
            final = Match.objects.get(
                tournament=final_tournament,
                gender_type=gender,
                bracket=Match.Bracket.WINNERS,
                round_number=2,
            )
            assert final.player1_id is None
            assert final.player2_id is None
        assert not Match.objects.filter(
            tournament=final_tournament, bracket=Match.Bracket.THIRD_PLACE
        ).exists()

    def test_per_gender_limit_is_six(self, staff_client, final_tournament, player_factory):
        men = [player_factory(gender="male") for _ in range(6)]
        for player in men:
            TournamentRegistration.objects.create(
                tournament=final_tournament,
                player=player,
                status=TournamentRegistration.Status.APPROVED,
            )

        extra_man = player_factory(gender="male")
        response = staff_client.post(
            "/api/registrations/",
            {"tournament": final_tournament.id, "player": extra_man.id},
            format="json",
        )
        assert response.status_code == 400

        woman = player_factory(gender="female")
        response = staff_client.post(
            "/api/registrations/",
            {"tournament": final_tournament.id, "player": woman.id},
            format="json",
        )
        assert response.status_code == 201
