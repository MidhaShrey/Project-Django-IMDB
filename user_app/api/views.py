from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from user_app.api.serializers import RegistrationSerializer
from user_app.models import create_auth_token

# Function-based view for user registration
@api_view(['POST',])
def registration_view(request):
    if request.method == 'POST':
        serializer = RegistrationSerializer(data=request.data)

        data = {}

        if serializer.is_valid():
            account = serializer.save()

            data['response'] = "Registration successful!"
            data['username'] = account.username
            data['email'] = account.email

            token, _ = Token.objects.get_or_create(user=account)
            data['token'] = token.key

            return Response(data, status=status.HTTP_201_CREATED)
        
        else:
            data = serializer.errors
        
        return Response(data, status=status.HTTP_400_BAD_REQUEST)

@api_view(['POST',])
@permission_classes([IsAuthenticated])
def logout_view(request):
    if request.method == 'POST':
        request.user.auth_token.delete()
        data = {
            'response': 'Logout successful!'}
        return Response(data, status=status.HTTP_200_OK)