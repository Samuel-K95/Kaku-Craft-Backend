from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class OptionalPageNumberPagination(PageNumberPagination):
	"""Paginate only when the client asks (`page` or `page_size` present).

	Callers that never send either param keep receiving a plain list, so
	existing consumers (landing page, admin dashboards) are unaffected.
	Out-of-range or malformed page numbers clamp instead of 404ing.
	"""

	page_size = 10
	page_size_query_param = "page_size"
	allowed_page_sizes = (10, 25, 50)
	max_page_size = 50

	def get_page_size(self, request):
		raw = request.query_params.get(self.page_size_query_param)
		try:
			size = int(raw)
		except (TypeError, ValueError):
			return self.page_size
		return size if size in self.allowed_page_sizes else self.page_size

	def paginate_queryset(self, queryset, request, view=None):
		params = request.query_params
		if self.page_query_param not in params and self.page_size_query_param not in params:
			return None
		paginator = self.django_paginator_class(queryset, self.get_page_size(request))
		self.page = paginator.get_page(params.get(self.page_query_param, 1))
		self.request = request
		return list(self.page)

	def get_paginated_response(self, data):
		paginator = self.page.paginator
		return Response(
			{
				"count": paginator.count,
				"page": self.page.number,
				"page_size": paginator.per_page,
				"total_pages": paginator.num_pages,
				"next": self.get_next_link(),
				"previous": self.get_previous_link(),
				"results": data,
			}
		)
