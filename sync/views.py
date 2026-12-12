from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import SyncOperation
from .serializers import SyncOperationCreateSerializer, SyncOperationReadSerializer
from .services import register_operation

class SyncOperationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = SyncOperation.objects.filter(user=request.user).order_by("-created_at")
        status_filter = request.query_params.get("status")
        allowed = {item[0] for item in SyncOperation.STATUS_CHOICES}
        if status_filter:
            if status_filter not in allowed:
                return Response({"detail": "Invalid status filter."},
                                status=status.HTTP_400_BAD_REQUEST)
            queryset = queryset.filter(status=status_filter)
        return Response({"results": SyncOperationReadSerializer(queryset[:50], many=True).data,
                         "limit": 50})

    def post(self, request):
        serializer = SyncOperationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj, created = register_operation(
            user=request.user,
            operation_id=serializer.validated_data["operation_id"],
            operation_type=serializer.validated_data["operation_type"],
            payload=serializer.validated_data["payload"],
        )
        data = SyncOperationReadSerializer(obj).data
        data["duplicate_request"] = not created
        return Response(data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

class SyncOperationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, operation_id):
        obj = SyncOperation.objects.filter(
            user=request.user, operation_id=operation_id
        ).first()
        if obj is None:
            return Response({"detail": "Synchronisation operation not found."},
                            status=status.HTTP_404_NOT_FOUND)
        return Response(SyncOperationReadSerializer(obj).data)
