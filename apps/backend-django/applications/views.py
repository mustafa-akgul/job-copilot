"""`/api/v1/applications`, behaving like routers/applications.py of the FastAPI backend.

Every query starts from `mine()`, so another user's record looks exactly like a missing one.
"""

from __future__ import annotations

from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from applications.models import Application
from applications.serializers import (
    ApplicationCreate,
    ApplicationRecord,
    ApplicationUpdate,
    ListQuery,
)

MAX_ROWS = 200


class Mine(APIView):
    def mine(self):
        return Application.objects.filter(user_id=self.request.user.user_id)

    def one(self, app_id: str) -> Application:
        found = self.mine().filter(pk=app_id).first()
        if found is None:
            raise exceptions.NotFound("Application not found")
        return found


class ApplicationList(Mine):
    def get(self, request) -> Response:
        query = ListQuery(data=request.query_params)
        try:
            query.is_valid(raise_exception=True)
        except exceptions.ValidationError as exc:
            exc.place = "query"
            raise
        rows = self.mine()[:min(query.validated_data["limit"], MAX_ROWS)]
        return Response(ApplicationRecord(rows, many=True).data)

    def post(self, request) -> Response:
        payload = ApplicationCreate(data=request.data)
        payload.is_valid(raise_exception=True)
        row = Application.objects.create(user_id=request.user.user_id, **payload.validated_data)
        return Response(ApplicationRecord(row).data, status.HTTP_201_CREATED)


class ApplicationDetail(Mine):
    def patch(self, request, app_id: str) -> Response:
        payload = ApplicationUpdate(data=request.data)
        payload.is_valid(raise_exception=True)
        row = self.one(app_id)
        # Null means "leave it", as in the original. An empty text does clear the notes.
        changes = {k: v for k, v in payload.validated_data.items() if v is not None}
        for field, value in changes.items():
            setattr(row, field, value)
        row.save(update_fields=list(changes))
        return Response(ApplicationRecord(row).data)

    def delete(self, request, app_id: str) -> Response:
        self.one(app_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
