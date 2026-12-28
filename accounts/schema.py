
import graphene
from graphene_django import DjangoObjectType
from .models import CustomUser

class UserType(DjangoObjectType):
    class Meta:
        model = CustomUser
        fields = ("username", "full_name", "email", "date_joined")

class AuthUserType(DjangoObjectType):
    class Meta:
        model = CustomUser
        fields = ("username", "full_name", "email", "phone", "date_joined", "ip_address", "location")

    permissions = graphene.List(graphene.String)

    def resolve_permissions(self, info):
        return [p for p in self.get_all_permissions()]

class Query(graphene.ObjectType):
    users = graphene.List(UserType)
    auth_user = graphene.Field(AuthUserType)

    def resolve_users(self, info):
        return CustomUser.objects.all()

    def resolve_auth_user(self, info):
        if not info.context.user.is_authenticated:
            return None
        return info.context.user

schema = graphene.Schema(query=Query)
