from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from drf_spectacular.generators import SchemaGenerator


class FinancialOpenAPITests(TestCase):
    def test_financial_endpoints_exist_in_openapi_schema(self):
        schema = SchemaGenerator().get_schema(request=None, public=True)
        paths = schema["paths"]
        expected_paths = {
            "/api/financial/wallet/",
            "/api/financial/wallet/me/",
            "/api/financial/buildings/{building_id}/wallet/credit/",
            "/api/financial/buildings/{building_id}/charges/",
            "/api/financial/buildings/{building_name}/monthly-charges/",
            "/api/financial/charges/",
            "/api/financial/charges/{charge_id}/pay/",
            "/api/financial/charges/{charge_id}/mark-paid/",
            "/api/financial/statements/",
            "/api/financial/payment-history/",
            "/api/financial/service-requests/{service_request_id}/settlement-preview/",
            "/api/financial/service-requests/{service_request_id}/settle/",
        }
        self.assertTrue(expected_paths.issubset(paths.keys()))

    def test_openapi_schema_validates(self):
        output = StringIO()
        call_command("spectacular", validate=True, stdout=output)
        self.assertIn("openapi:", output.getvalue())
