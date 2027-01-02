"""Office and project checks use synthetic data only."""
import contextlib
import io
import unittest
from argparse import Namespace
from unittest.mock import patch

import find


def job(identifier, **fields):
    return dict(dict(id=identifier, company='acme', role=identifier, location='Example City',
                     office='North Campus', project='Forecasting', job_id=identifier,
                     url='https://example.org/' + identifier, status='new', fit=4), **fields)


class OverlapTests(unittest.TestCase):
    def test_other_project_or_office_is_fine(self):
        for changes in (dict(office='South Campus'), dict(project='Planning'), dict(company='other')):
            self.assertIsNone(find.overlap_reason(job('a'), job('b', **changes)))

    def test_different_title_and_id_are_insufficient(self):
        self.assertTrue(find.overlap_reason(job('a'), job('b', office='NORTH-CAMPUS')))
        self.assertTrue(find.overlap_reason(job('a'), job('b', office=None, project='unknown')))

    def test_exact_posting_still_wins(self):
        for changes in (dict(job_id='a'), dict(url='https://example.org/a?utm_source=example')):
            self.assertTrue(find.overlap_reason(job('a'), job('b', office='Elsewhere', **changes)))

    def test_priority_and_submissions(self):
        db = dict(companies=[dict(id='acme')], apps=[], portals=[],
                  openings=[job('weak', fit=3), job('strong', fit=5), job('other', project='Planning')])
        def check(identifier):
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    find.cmd_overlap(db, Namespace(ids=[identifier]))
                except SystemExit as exc:
                    return exc.code
            return 0
        self.assertEqual(check('strong'), 0)
        self.assertEqual(check('weak'), 2)
        db['apps'].append(job('past', stage='rejected', applied_date='2027-01-01'))
        self.assertEqual(check('strong'), 2)
        self.assertEqual(check('other'), 0)


class CompanyLimits(unittest.TestCase):
    def setUp(self):
        self.company = dict(id='acme', name='Acme')
        self.db = dict(companies=[self.company], portals=[],
                       apps=[job(str(n), stage='rejected', applied_date='2027-01-01') for n in range(9)],
                       openings=[job('weak', fit=3, office='South Campus'), job('strong', fit=5, project='Other')])

    def eligible(self):
        return [j['id'] for j in find.to_apply(self.db)[0] if not j['over']]

    def test_default_includes_prior_submissions_and_best_queued(self):
        self.assertEqual(self.eligible(), ['strong'])
        self.db['apps'].append(job('ten', stage='referred', applied_date='2027-01-02'))
        self.assertEqual(self.eligible(), [])
        self.db['companies'].append(dict(id='beta'))
        self.db['openings'].append(job('elsewhere', company='beta'))
        self.assertEqual(self.eligible(), ['elsewhere'])

    def test_override_and_employer_cap(self):
        self.company.update(owner_limit=12)
        self.assertEqual(self.eligible(), ['strong', 'weak'])
        self.company.update(apply_limit=9)
        self.assertEqual(self.eligible(), [])
        self.company.update(apply_limit=20, owner_limit=9)
        self.assertEqual(self.eligible(), [])

    def test_explicit_job_cannot_bypass_limit(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(find, 'add_entries') as add:
            find.cmd_logins(self.db, Namespace(jobs=['weak'], top=None, add=True))
            self.assertEqual(add.call_args.args[-1], [])
            with self.assertRaises(SystemExit) as result:
                find.cmd_overlap(self.db, Namespace(ids=['weak']))
        self.assertEqual(result.exception.code, 2)
        self.assertIn('ask the owner', out.getvalue())
        self.assertIn('0 jobs at 0 companies', out.getvalue())

    def test_no_hold_or_invalid_limit_bypass(self):
        self.company.update(hold='wait')
        self.assertEqual(self.eligible(), [])
        self.company.update(hold='', owner_limit=-1)
        with self.assertRaises(SystemExit):
            self.eligible()


if __name__ == '__main__':
    unittest.main()
