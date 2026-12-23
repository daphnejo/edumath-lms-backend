from django.db import transaction
from rest_framework import serializers, status, viewsets
from rest_framework.response import Response

from accounts.models import User
from config.pagination import StandardResultsSetPagination
from config.permissions import IsAdminRole
from courses.models import (
    Answer,
    Course,
    GlossaryTerm,
    Material,
    Module,
    Question,
    Reference,
    TestResult,
    Topic,
)


class AdminPagination(StandardResultsSetPagination):
    page_size = 20
    max_page_size = 200


# ---------- Serializers ----------

class AdminCourseSerializer(serializers.ModelSerializer):
    modules_count = serializers.IntegerField(source="modules.count", read_only=True)

    class Meta:
        model = Course
        fields = ("id", "title", "slug", "description", "is_active", "created_at", "modules_count")
        read_only_fields = ("id", "created_at", "modules_count")


class AdminModuleSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    topics_count = serializers.IntegerField(source="topics.count", read_only=True)

    class Meta:
        model = Module
        fields = ("id", "course", "course_title", "title", "slug", "description", "order", "is_active", "topics_count")
        read_only_fields = ("id", "course_title", "topics_count")


class AdminTopicSerializer(serializers.ModelSerializer):
    module_title = serializers.CharField(source="module.title", read_only=True)
    questions_count = serializers.IntegerField(source="questions.count", read_only=True)
    materials_count = serializers.IntegerField(source="materials.count", read_only=True)

    class Meta:
        model = Topic
        fields = (
            "id", "module", "module_title", "title", "slug", "description",
            "order", "is_active", "questions_count", "materials_count",
        )
        read_only_fields = ("id", "module_title", "questions_count", "materials_count")


class AdminMaterialSerializer(serializers.ModelSerializer):
    topic_title = serializers.CharField(source="topic.title", read_only=True)

    class Meta:
        model = Material
        fields = (
            "id", "topic", "topic_title", "title", "description",
            "material_type", "external_url", "order", "uploaded_at",
        )
        read_only_fields = ("id", "topic_title", "uploaded_at")


class AdminAnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Answer
        fields = ("id", "text", "is_correct")


class AdminQuestionSerializer(serializers.ModelSerializer):
    answers = AdminAnswerSerializer(many=True)
    topic_title = serializers.CharField(source="topic.title", read_only=True)

    class Meta:
        model = Question
        fields = ("id", "topic", "topic_title", "text", "order", "is_active", "answers")
        read_only_fields = ("id", "topic_title")

    def validate_answers(self, value):
        if len(value) < 2:
            raise serializers.ValidationError("Kamida 2 ta javob varianti bo‘lishi kerak.")
        correct_count = sum(1 for a in value if a.get("is_correct"))
        if correct_count != 1:
            raise serializers.ValidationError("Aynan 1 ta to‘g‘ri javob belgilanishi kerak.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        answers_data = validated_data.pop("answers")
        question = Question.objects.create(**validated_data)
        for ans in answers_data:
            Answer.objects.create(
                question=question,
                text=ans["text"],
                is_correct=bool(ans.get("is_correct", False)),
            )
        return question

    @transaction.atomic
    def update(self, instance, validated_data):
        answers_data = validated_data.pop("answers", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if answers_data is not None:
            instance.answers.all().delete()
            for ans in answers_data:
                Answer.objects.create(
                    question=instance,
                    text=ans["text"],
                    is_correct=bool(ans.get("is_correct", False)),
                )
        return instance


class AdminGlossarySerializer(serializers.ModelSerializer):
    class Meta:
        model = GlossaryTerm
        fields = ("id", "term_uz", "term_en", "term_ru", "definition")


class AdminReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reference
        fields = ("id", "title", "author", "year", "link", "description")


class AdminUserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "password", "role", "is_active", "is_email_verified")

    def validate_email(self, value):
        email = value.lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("Bu email allaqachon mavjud.")
        return email

    def create(self, validated_data):
        password = validated_data.pop("password")
        role = validated_data.get("role", User.Role.STUDENT)
        return User.objects.create_user(
            password=password,
            is_staff=(role == User.Role.ADMIN),
            **validated_data,
        )


# ---------- ViewSets ----------

class AdminCourseViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminCourseSerializer
    queryset = Course.objects.all().order_by("id")
    pagination_class = None


class AdminModuleViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminModuleSerializer
    queryset = Module.objects.select_related("course").all().order_by("order", "id")
    pagination_class = None


class AdminTopicViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminTopicSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Topic.objects.select_related("module").all().order_by("module__order", "order", "id")
        module_id = self.request.query_params.get("module")
        if module_id:
            qs = qs.filter(module_id=module_id)
        return qs


class AdminMaterialViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminMaterialSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Material.objects.select_related("topic").all().order_by("order", "id")
        topic_id = self.request.query_params.get("topic")
        if topic_id:
            qs = qs.filter(topic_id=topic_id)
        return qs


class AdminQuestionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminQuestionSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Question.objects.select_related("topic").prefetch_related("answers").all().order_by("order", "id")
        topic_id = self.request.query_params.get("topic")
        if topic_id:
            qs = qs.filter(topic_id=topic_id)
        return qs


class AdminGlossaryViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminGlossarySerializer
    pagination_class = AdminPagination

    def get_queryset(self):
        qs = GlossaryTerm.objects.all().order_by("term_uz")
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(term_uz__icontains=search) | qs.filter(term_en__icontains=search) | qs.filter(term_ru__icontains=search)
        return qs


class AdminReferenceViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminReferenceSerializer
    pagination_class = AdminPagination

    def get_queryset(self):
        qs = Reference.objects.all().order_by("id")
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(title__icontains=search) | qs.filter(author__icontains=search)
        return qs


class AdminResultDeleteViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAdminRole]
    queryset = TestResult.objects.all()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
