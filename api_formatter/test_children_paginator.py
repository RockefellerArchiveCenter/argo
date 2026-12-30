from unittest.mock import MagicMock

from django.test import RequestFactory, SimpleTestCase

from .view_helpers import ChildrenPaginator


class TestChildrenPaginator(SimpleTestCase):

    def setUp(self):
        self.queryset = MagicMock()
        self.queryset.count.return_value = 10010
        self.paginator = ChildrenPaginator()

    def page(self, offset, limit):
        request = RequestFactory().get('/children/', {'offset': offset, 'limit': limit})
        return self.paginator.paginate_queryset(self.queryset, request)

    def test_page_ending_at_window_uses_slice(self):
        self.queryset.__getitem__.return_value = [9998, 9999]
        self.assertEqual(self.page(9998, 2), [9998, 9999])
        self.queryset.__getitem__.assert_called_once_with(slice(9998, 10000))
        self.queryset.params.assert_not_called()

    def test_page_crossing_window_stops_and_closes_ordered_scan(self):
        hits = iter(range(10010))
        scan = self.queryset.params.return_value.scan.return_value
        scan.__iter__.return_value = hits
        self.assertEqual(self.page(9999, 3), [9999, 10000, 10001])
        self.queryset.params.assert_called_once_with(preserve_order=True)
        self.queryset.__getitem__.assert_not_called()
        self.assertEqual(next(hits), 10002)
        scan.close.assert_called_once_with()

    def test_deep_final_page_keeps_count_and_requested_limit(self):
        scan = self.queryset.params.return_value.scan.return_value
        scan.__iter__.return_value = iter(range(10010))
        self.assertEqual(self.page(10000, 50), list(range(10000, 10010)))
        self.assertEqual(self.paginator.count, 10010)
        self.assertEqual(self.paginator.limit, 50)

    def test_short_last_page_does_not_request_past_the_window(self):
        self.queryset.count.return_value = 10000
        self.queryset.__getitem__.return_value = [9999]
        self.assertEqual(self.page(9999, 50), [9999])
        self.queryset.__getitem__.assert_called_once_with(slice(9999, 10000))
        self.queryset.params.assert_not_called()

    def test_empty_pages_do_not_search_or_scan(self):
        for offset, limit in [(10010, 10), (10011, 10), (10001, 0)]:
            with self.subTest(offset=offset, limit=limit):
                self.assertEqual(self.page(offset, limit), [])
        self.queryset.__getitem__.assert_not_called()
        self.queryset.params.assert_not_called()
