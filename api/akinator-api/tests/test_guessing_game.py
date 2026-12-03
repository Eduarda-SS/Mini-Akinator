import unittest
from unittest.mock import patch

from akinator_api.domain.models import Animal, Caracteristica
from akinator_api.routers import game
from akinator_api.schemas.game import AdivinhaGameRequest, AdivinhaGuessRequest
from akinator_api.services.sessions import GameSessionStore


class FakeRepository:
    def __init__(self):
        self.animals = [
            Animal(1, "Tigre", {"stripes": True, "mammal": True}),
            Animal(2, "Leão", {"stripes": False, "mammal": True}),
        ]
        self.characteristics = [
            Caracteristica(1, "stripes", "Tem listras?"),
            Caracteristica(2, "mammal", "É mamífero?"),
        ]

    def listar_animais(self):
        return self.animals

    def listar_caracteristicas(self):
        return self.characteristics


class GuessingGameTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeRepository()
        self.sessions = GameSessionStore()
        with (
            patch("akinator_api.routers.game.random.choice", return_value=self.repository.animals[0]),
            patch("akinator_api.routers.game.random.shuffle", side_effect=lambda items: None),
        ):
            self.started = game.adivinha_start(self.repository, self.sessions)
        self.game_id = self.started["gameId"]

    def test_normal_mode_keeps_revealing_hints_after_the_full_list(self):
        hints = [
            game.adivinha_hint(
                AdivinhaGameRequest(gameId=self.game_id),
                self.sessions,
            )
            for _ in range(6)
        ]

        self.assertEqual(self.started["score"], 1500)
        self.assertEqual([hint["used"] for hint in hints], [1, 2, 3, 4, 5, 6])
        self.assertEqual([hint["repeated"] for hint in hints], [
            False, False, True, True, True, True,
        ])
        self.assertEqual(
            [hint["hint"]["text"] for hint in hints],
            ["Tem listras?", "É mamífero?"] * 3,
        )

    def test_incorrect_guesses_remove_twenty_points_until_zero(self):
        for _ in range(3):
            game.adivinha_hint(
                AdivinhaGameRequest(gameId=self.game_id),
                self.sessions,
            )
        request = AdivinhaGuessRequest(gameId=self.game_id, animalId=2)

        for expected_score in range(1480, -1, -20):
            result = game.adivinha_guess(request, self.repository, self.sessions)
            self.assertFalse(result["correct"])
            self.assertEqual(result["score"], expected_score)
            self.assertEqual(result["lostPoints"], 20)

        no_points_left = game.adivinha_guess(request, self.repository, self.sessions)
        self.assertEqual(no_points_left["score"], 0)
        self.assertEqual(no_points_left["lostPoints"], 0)

        correct_guess = game.adivinha_guess(
            AdivinhaGuessRequest(gameId=self.game_id, animalId=1),
            self.repository,
            self.sessions,
        )
        self.assertTrue(correct_guess["correct"])
        self.assertEqual(correct_guess["score"], 0)

    def test_giving_up_returns_the_current_score(self):
        game.adivinha_guess(
            AdivinhaGuessRequest(gameId=self.game_id, animalId=2),
            self.repository,
            self.sessions,
        )

        result = game.adivinha_give_up(
            AdivinhaGameRequest(gameId=self.game_id),
            self.sessions,
        )

        self.assertEqual(result["score"], 1480)


if __name__ == "__main__":
    unittest.main()
