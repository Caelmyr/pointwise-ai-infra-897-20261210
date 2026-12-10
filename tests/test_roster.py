from clubpair.specimens import member, permit

from support import DeskCase


class TestRoster(DeskCase):
    def test_unique_reference_per_season(self):
        self.players('A')
        with self.assertRaisesRegex(ValueError, 'already registered'):
            self.meet.post('/members/enroll', member('B', anchor=1))
        self.players('A', season='autumn')
        self.assertEqual(self.read('/members/reference')['reference'], 'A')
        self.assertEqual(self.read('/members/reference', season='autumn')['reference'], 'A')

    def test_closed_registration_boundary(self):
        self.players('C')
        self.assertEqual(self.read('/members/groups', cutoff=150)['clubs']['Cedar']['current'], ['C'])
        self.assertEqual(self.read('/members/groups', cutoff=151)['clubs']['Cedar']['expired'], ['C'])
        with self.assertRaisesRegex(ValueError, 'outside'):
            self.meet.post('/permits/issue', permit('C', at=151))

    def test_roster_key_conflict_preserves_enrollment(self):
        first = member('C', 'Birch')
        self.assertEqual(self.meet.post('/members/enroll', first), first)
        self.assertEqual(self.meet.post('/members/enroll', first), first)
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.meet.post('/members/enroll', first | {'max_fee': 0})
        listed = self.read('/members/applications', club='Birch', first=100, last=150)
        self.assertEqual(listed['records'][0]['budget'], 200)

    def test_invalid_enrollment_fields(self):
        for invalid in ({'anchor': True}, {'due': 99}, {'entered': -1}, {'max_fee': 20.5}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.meet.post('/members/enroll', member('C') | invalid)
        self.assertEqual(self.read('/members/groups', cutoff=142)['clubs'], {})

    def test_other_club_directory(self):
        self.players('A', 'C')
        self.meet.post('/members/enroll', member('H', 'Birch'))
        entry = self.read('/members/opponents', player='C')
        self.assertEqual(entry['same_club'], [{'player': 'A', 'club': 'Cedar', 'reference': True}])
        self.assertEqual([item['player'] for item in entry['other_clubs']], ['H'])

    def test_handover_counts_only_open_applications(self):
        self.players('A')
        self.meet.post('/members/enroll', member('D', due=120, max_fee=30))
        self.meet.post('/members/enroll', member('G', entered=140, max_fee=50))
        snapshot = self.read('/members/handover', club='Cedar', cutoff=130)
        self.assertEqual([item['state'] for item in snapshot['roster']], ['closed', 'accepting', 'future'])
        self.assertEqual(snapshot['available_fee_ceiling'], 200)

    def test_pending_to_signed_application(self):
        self.players('C')
        rows = self.read('/members/applications', club='Cedar', first=150, last=150)
        self.assertEqual(rows['by_state'], {'waiting': 1})
        self.meet.post('/permits/issue', permit('C', mode='home', hall='Club'))
        rows = self.read('/members/applications', club='Cedar', first=150, last=150)
        self.assertEqual(rows['by_state'], {'home': 1})

    def test_practice_register_excludes_visiting_or_expired_chess_players(self):
        self.players('A', 'H')
        self.meet.post('/members/enroll', member('LocalLate', due=104))
        self.meet.post('/members/enroll', member('Visitor', club='Birch'))
        listed = self.read('/members/practice', player='H', at=110)
        self.assertEqual(listed['available_partners'], ['A'])
        self.assertEqual(listed['club'], 'Cedar')
