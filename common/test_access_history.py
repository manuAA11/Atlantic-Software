"""Event evidence and legacy compatibility, independent of Tk/network."""
import unittest
from common.gym_time import checkin_reason, checkin_result_text

class AccessHistory(unittest.TestCase):
    def test_recorded_reason_wins_over_later_or_unknown_fields(self):
        row={'result':'DENEGADA','access_reason':'Membresía vencida','status':'AL DÍA','membership_end':'2099-01-01'}
        self.assertEqual(checkin_reason(row),'Membresía vencida')

    def test_missing_reason_is_never_guessed(self):
        for row in ({}, {'result':'PERMITIDA','ticket_consumed':False},
                    {'result':'DENEGADA','membership_id':1,'status':'VENCIDO'},
                    {'result':'DENEGADA','notes':'Nota libre'}, {'notes':42},
                    {'result':'PERMITIDA','ticket_consumed':'true'}):
            self.assertEqual(checkin_reason(row),'Motivo no registrado')

    def test_legacy_evidence_has_result_sensitive_precedence(self):
        for row,expected in [
            ({'result':'PERMITIDA','ticket_consumed':True},'Tiquetera · 1 entrada descontada'),
            ({'result':'PERMITIDA','already_consumed_today':True},'Reentrada · sin descuento'),
            ({'result':'PERMITIDA','notes':'Autorización manual del administrador','ticket_consumed':True},'Autorización excepcional'),
            ({'result':'DENEGADA','notes':'CHECK_IN_DENIED_MEMBERSHIP_FROZEN'},'Membresía congelada'),
            ({'result':'DENEGADA','notes':'INTERNAL_MEMBERSHIP_INACTIVE'},'Autorización interna no vigente')]:
            self.assertEqual(checkin_reason(row),expected)

    def test_result_presentation_preserves_source(self):
        row={'result':'PERMITIDA','ticket_consumed':True}
        self.assertEqual(checkin_result_text(row),'Permitida')
        self.assertEqual(row['result'],'PERMITIDA')
        self.assertEqual(checkin_result_text({'result':'DENEGADA'}),'Denegada')

if __name__=='__main__': unittest.main()
