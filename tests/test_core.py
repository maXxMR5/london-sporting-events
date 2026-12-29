import unittest
from datetime import date
from collector.core import (distance_miles, home_venue, venue_index, build_event,
                            sport_from_text, are_duplicates, deduplicate, window, season_for)

EMIRATES = {"id":"emirates","name":"Emirates Stadium","lat":51.5549,"lon":-0.1084,"teams":["Arsenal FC","Arsenal"]}
TWICKENHAM = {"id":"twickenham","name":"Allianz Stadium","lat":51.4559,"lon":-0.3419,"teams":["England Rugby"]}
FAR = {"id":"far","name":"Too Far","lat":51.9,"lon":-0.1,"teams":["Test"]}

def fixture(title, date_str="2027-02-14", sport="Football", venue=EMIRATES, time="15:00", source="Official",confidence="official"):
    return build_event(sport=sport,title=title,date_str=date_str,venue=venue,
                       start_time=time,competition="Fixture",source=source,
                       source_url="https://example.com/fixture",confidence=confidence)

class CoreTests(unittest.TestCase):
    def test_geography_centre(self):
        self.assertAlmostEqual(distance_miles(51.5074,-0.1278),0,places=4)
    def test_twick_enclosed_and_far_excluded(self):
        self.assertTrue(9 < distance_miles(TWICKENHAM['lat'],TWICKENHAM['lon']) < 15)
        self.assertIsNone(fixture('Event',venue=FAR))
    def test_home_venue_alias(self):
        idx=venue_index([EMIRATES])
        self.assertEqual(home_venue('Arsenal F.C.',idx)['id'],'emirates')
        self.assertIsNone(home_venue('Arsenal Under 18s',idx))
        self.assertIsNone(home_venue('Arsenal Women',idx))
    def test_sport_classification(self):
        self.assertEqual(sport_from_text('London international rugby','Sports'),'Rugby Union')
        self.assertEqual(sport_from_text('International T20'), 'Cricket')
        self.assertIsNone(sport_from_text('Rugby League international'))
        self.assertIsNone(sport_from_text('Concert at the stadium'))
    def test_disallowed_admissions(self):
        self.assertIsNone(fixture('VIP hospitality package'))
    def test_distinct_darts_sessions(self):
        a=fixture('PDC World Darts afternoon',sport='Darts',time='12:30')
        b=fixture('PDC World Darts evening',sport='Darts',time='19:00')
        self.assertFalse(are_duplicates(a,b))
        self.assertEqual(len(deduplicate([a,b])),2)
    def test_duplicate_football_sources(self):
        a=fixture('Arsenal FC v Chelsea FC',source='Official',confidence='official')
        b=fixture('Arsenal vs Chelsea',source='OpenFootball',confidence='provisional')
        self.assertTrue(are_duplicates(a,b))
        result=deduplicate([b,a]);self.assertEqual(len(result),1)
        self.assertEqual(result[0]['source'],'Official')
    def test_window_inclusive(self):
        self.assertEqual(window(date(2026,12,29))[1],date(2027,3,28))
    def test_season(self):
        self.assertEqual(season_for(date(2027,3,1)), '2026-27')
        self.assertEqual(season_for(date(2027,7,1)), '2027-28')
    def test_missing_venue_and_invalid_date(self):
        self.assertIsNone(build_event(sport='Football',title='A v B',date_str='2027-01-01',venue=None,source='x',source_url=''))
        self.assertIsNone(build_event(sport='Football',title='A v B',date_str='not-date',venue=EMIRATES,source='x',source_url=''))

if __name__=='__main__': unittest.main()
