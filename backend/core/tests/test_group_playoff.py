from datetime import date, timedelta

import pytest

from core.models import Match, Tournament, TournamentRegistration


@pytest.fixture
def group_tournament(db):
    return Tournament.objects.create(
        name="Group Cup",
        kind=Tournament.Kind.DOUBLES,
        gender_type="male",
        format=Tournament.Format.GROUP_PLAYOFF,
        status=Tournament.Status.REGISTRATION,
        start_date=date.today() + timedelta(days=30),
        max_players=16,
        group_count=3,
        group_advance=2,
        playoff_wildcards=2,
    )


@pytest.mark.django_db
class TestGroupPlayoff:
    def test_empty_bracket_creates_groups_and_playoff(self, staff_client, group_tournament):
        response = staff_client.post(
            f"/api/tournaments/{group_tournament.id}/generate_bracket/",
            {"allow_empty": True},
            format="json",
        )

        assert response.status_code == 201
        matches = list(Match.objects.filter(tournament=group_tournament))
        group_matches = [m for m in matches if m.bracket == Match.Bracket.GROUP]
        winners = [m for m in matches if m.bracket == Match.Bracket.WINNERS]

        assert {m.group for m in group_matches} == {"A", "B", "C"}
        assert len(group_matches) == 35
        assert len(winners) == 7
        assert any(m.bracket == Match.Bracket.THIRD_PLACE for m in matches)
        assert all(m.player1_id is None and m.player2_id is None for m in matches)

    def test_empty_schedule_can_be_created(self, staff_client, group_tournament):
        staff_client.post(
            f"/api/tournaments/{group_tournament.id}/generate_bracket/",
            {"allow_empty": True},
            format="json",
        )

        response = staff_client.post(
            f"/api/tournaments/{group_tournament.id}/generate_schedule/",
            {"allow_tbd": True},
            format="json",
        )

        assert response.status_code == 200
        assert response.json()["scheduled_count"] == 43

    def test_fill_playoff_after_group_stage(
        self, staff_client, group_tournament, player_factory
    ):
        players = [player_factory() for _ in range(16)]
        for pair_index in range(8):
            for player in players[pair_index * 2:pair_index * 2 + 2]:
                TournamentRegistration.objects.create(
                    tournament=group_tournament,
                    player=player,
                    status=TournamentRegistration.Status.APPROVED,
                    pair_id=pair_index + 1,
                    seed=pair_index + 1,
                )

        staff_client.post(
            f"/api/tournaments/{group_tournament.id}/generate_bracket/",
            {},
            format="json",
        )
        for match in Match.objects.filter(
            tournament=group_tournament, bracket=Match.Bracket.GROUP
        ):
            match.status = Match.Status.FINISHED
            match.winner = match.player1
            match.set1_home = 6
            match.set1_away = 2
            match.save(update_fields=["status", "winner", "set1_home", "set1_away"])

        response = staff_client.post(
            f"/api/tournaments/{group_tournament.id}/fill_playoff/",
            {},
            format="json",
        )

        assert response.status_code == 200
        first_round = Match.objects.filter(
            tournament=group_tournament,
            bracket=Match.Bracket.WINNERS,
            round_number=1,
        )
        assert first_round.count() == 4
        assert all(match.player1_id and match.player2_id for match in first_round)

    def test_doubles_limit_is_pairs(self, staff_client, group_tournament, player_factory):
        players = [player_factory() for _ in range(32)]
        for pair_index in range(16):
            for player in players[pair_index * 2:pair_index * 2 + 2]:
                TournamentRegistration.objects.create(
                    tournament=group_tournament,
                    player=player,
                    status=TournamentRegistration.Status.APPROVED,
                    pair_id=pair_index + 1,
                )

        extra = [player_factory() for _ in range(2)]
        response = staff_client.post(
            "/api/registrations/",
            {
                "tournament": group_tournament.id,
                "player": extra[0].id,
                "partner": extra[1].id,
            },
            format="json",
        )

        assert response.status_code == 400
        assert "нет свободных мест" in response.json()["tournament"][0]

    def test_ninth_pair_fits_sixteen_pair_limit(self, staff_client, group_tournament, player_factory):
        players = [player_factory() for _ in range(18)]
        for pair_index in range(8):
            for player in players[pair_index * 2:pair_index * 2 + 2]:
                TournamentRegistration.objects.create(
                    tournament=group_tournament,
                    player=player,
                    status=TournamentRegistration.Status.APPROVED,
                    pair_id=pair_index + 1,
                )

        response = staff_client.post(
            "/api/registrations/",
            {
                "tournament": group_tournament.id,
                "player": players[16].id,
                "partner": players[17].id,
            },
            format="json",
        )

        assert response.status_code == 201
