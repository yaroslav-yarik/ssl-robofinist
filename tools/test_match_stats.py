import unittest
from match_stats import MatchStats

class StatisticsTests(unittest.TestCase):
    def test_quarters_time_not_frame_counts_and_missing_data_excluded(self):
        s=MatchStats();robots={'blue':[],'yellow':[]}
        for base,x in enumerate((-1700,-600,600,1700)):
            s.reset_observation();s.observe(base,(x,0),robots);s.observe(base+.1*(base+1)/2,(x,0),robots)
        self.assertEqual([round(x) for x in s.snapshot()['quarter_percent']],[10,20,30,40])
        before=sum(s.quarters);s.observe(100,(0,0),robots);self.assertEqual(sum(s.quarters),before)
    def test_shots_both_colors_once_and_miss_not_counted(self):
        for color,sign in [('blue',1),('yellow',-1)]:
            for goalward in (True,False):
                s=MatchStats();robots={color:[{'id':1,'x':sign*400,'y':0}]}
                s.observe(0,(sign*400,0),robots);s.observe(.05,(sign*500,0),robots)
                s.observe(.1,(sign*600,0 if goalward else 400),robots)
                s.observe(.15,(sign*700,0 if goalward else 800),robots)
                self.assertEqual(s.shots[color],int(goalward))
    def test_near_post_miss_is_still_a_goal_attempt(self):
        s=MatchStats();r={'blue':[{'id':1,'x':400,'y':0}]}
        s.observe(0,(400,0),r);s.observe(.05,(500,20),r);s.observe(.1,(600,40),r)
        self.assertEqual(s.shots['blue'],1)
    def test_reset_or_free_ball_does_not_count_shot(self):
        s=MatchStats();s.observe(0,(0,0),{});s.observe(.05,(100,0),{});self.assertEqual(s.shots['blue'],0)
        s.reset_observation();s.observe(.1,(1500,0),{});self.assertEqual(s.shots['blue'],0)
    def test_counters_deduplicate_restart_and_persist(self):
        s=MatchStats()
        for _ in range(3):s.team_events('blue',1,{'launched':4,'received':2})
        s.team_events('blue',2,{'launched':1,'received':1})
        self.assertEqual(s.passes['blue'],{'total':5,'successful':3})
        restored=MatchStats(s.snapshot());self.assertEqual(restored.passes,s.passes)
        restored.team_events('yellow',3,{'launched':2,'received':0})
        self.assertEqual(restored.passes['yellow']['total'],2)
    def test_ambiguous_duel_not_assigned_to_wrong_team(self):
        s=MatchStats();r={'blue':[{'id':1,'x':-90,'y':0}],'yellow':[{'id':1,'x':90,'y':0}]}
        s.observe(0,(0,0),r);s.observe(.02,(0,0),r);s.observe(.12,(300,0),r)
        self.assertEqual(sum(s.shots.values()),0)

if __name__=='__main__':unittest.main()
