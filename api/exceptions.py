from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status


def custom_exception_handler(exc, context):
    """Ensure API errors are returned as clean JSON without leaking
    internal stack traces to the client.
    """
    response = exception_handler(exc, context)

    if response is not None:
        return response

    return Response(
        {'detail': 'An unexpected error occurred. Please try again later.'},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
