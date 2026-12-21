from django.shortcuts import render, redirect, HttpResponse
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from allauth.socialaccount.models import SocialToken
import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from django.utils import timezone
from datetime import datetime, timezone as dt_timezone
from allauth.socialaccount.models import SocialToken, SocialApp


from Email_Reader.models import Email




SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

def home(request):
    return render(request, "home.html")

def logout_view(request):
    logout(request)
    return redirect("/")

@login_required
def dashboard(request):
    emails = Email.objects.filter(
        received_for = request.user.email
    )
    return render(request, "dashboard.html", {"emails" : emails})



@login_required
def fetch_emails(request):
   
    token = SocialToken.objects.get(account__user=request.user, account__provider='google')
    app = SocialApp.objects.get(provider='google')

    credentials = Credentials(
        token=token.token,
        refresh_token=token.token_secret,
        token_uri='https://oauth2.googleapis.com/token',
        client_id=app.client_id,
        client_secret=app.secret,
    )

    service = build('gmail', 'v1', credentials=credentials)


    now = timezone.now()
    start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    start_timestamp = int(start_of_month.timestamp())

    
    query = f"after:{start_timestamp} subject:račun from:nekdo@example.com"
    messages = []
    gmail_request = service.users().messages().list(userId='me', q=query)

    while gmail_request is not None:
        response = gmail_request.execute()
        messages.extend(response.get('messages', []))
        gmail_request = service.users().messages().list_next(gmail_request, response)

   
    email_list = []
    for msg in messages:

        if Email.objects.filter(gmail_id=msg['id'],received_for=request.user.email).exists():
            continue
        msg_data = service.users().messages().get(userId='me', id=msg['id']).execute()

        timestamp_ms = int(msg_data['internalDate'])
        received_at = timezone.localtime(
            datetime.fromtimestamp(timestamp_ms / 1000.0, tz=dt_timezone.utc)
        )

        headers = msg_data.get('payload', {}).get('headers', [])
        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')

        email_list.append({
            'id': msg['id'],
            'subject': subject,
            'timestamp': received_at,
        })


        email_url = f"https://mail.google.com/mail/u/0/#all/{msg['id']}"
        Email.objects.update_or_create(
            gmail_id=msg['id'],
            defaults={
                'subject': subject,
                'received_at': received_at,
                'received_for': request.user.email,
                'gmail_url': email_url,
            }
        )

    return render(request, 'dashboard.html', {'emails': email_list})