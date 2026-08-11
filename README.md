# SafeAlert Advanced — Phone-Compatible SOS + SMS + Voice Calls

This version is designed for **mobile phones, tablets and desktop browsers** and includes real emergency notification support through **Twilio**.

## Important: SMS and voice calls need a provider

A browser cannot directly send an arbitrary SMS or place a normal phone call to another person's number.

For real automatic alerts, this project uses **Twilio**:
- SOS is stored immediately in SQLite.
- SMS is sent to every saved trusted contact.
- An automated voice call is placed to every saved trusted contact.
- Delivery/failure status is stored in the database.
- Location is included in the SMS when GPS coordinates are available.

You must configure your own Twilio account, phone number and credentials. Do not put credentials into frontend JavaScript.

## Install and run on Mac

```bash
cd SafeAlert_Advanced
chmod +x run_mac.sh
./run_mac.sh
```

Or manually:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 main.py
```

Default URL:

```text
http://127.0.0.1:8000
```

## Required Twilio environment variables

Before starting Flask:

```bash
export TWILIO_ACCOUNT_SID="ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
export TWILIO_AUTH_TOKEN="your_twilio_auth_token"
export TWILIO_FROM_NUMBER="+1xxxxxxxxxx"
export TWILIO_VOICE_URL="https://YOUR_PUBLIC_HTTPS_HOST/twilio/voice"
export PORT=8000
python3 main.py
```

`TWILIO_FROM_NUMBER` must be a Twilio number that is allowed to send SMS and make calls for your account.

### Voice calls

Twilio needs to reach the `/twilio/voice` endpoint from the public internet. `http://127.0.0.1:8000` is not publicly reachable.

For development, expose the Flask app through an HTTPS tunnel such as your own secure tunnel/reverse proxy and set:

```bash
export TWILIO_VOICE_URL="https://YOUR_PUBLIC_HTTPS_HOST/twilio/voice"
```

For production, deploy behind HTTPS.

## Phone compatibility

The UI is responsive and works across modern:
- Android Chrome
- iPhone Safari
- iPad Safari
- Android tablets
- Desktop Chrome/Edge/Firefox/Safari

### GPS requirement

Browser GPS requires permission and, on modern mobile browsers, normally a secure context (HTTPS). For a real deployed phone application, use HTTPS.

The SOS still gets recorded if the user denies GPS; the alert will simply have no coordinates.

### Voice SOS

The dashboard can optionally use browser speech recognition. Support varies by browser and OS. It is an additional convenience feature and should not be treated as the only emergency mechanism.

### Shake SOS

Device motion support varies by browser. On iOS, permission may be requested after the user taps the feature.

## Notification behavior

When SOS is pressed:

1. Alert is stored immediately.
2. Current GPS coordinates are captured when permitted.
3. SMS is attempted for every trusted contact.
4. Automated voice call is attempted for every trusted contact.
5. Success/failure is recorded in `notifications`.
6. The dashboard shows the number of SMS and voice calls sent.

If Twilio is not configured, the SOS still records locally, but **real SMS/calls cannot be sent**.

## Safety / production requirements

For a real-world emergency product, also add:
- HTTPS
- Twilio webhook signature validation
- rate limiting and anti-abuse protection
- secure secret management
- verified phone numbers where required by the provider
- privacy/consent and data retention controls
- monitoring and delivery callbacks
- a proper emergency-service escalation workflow

This demo does **not** directly contact police, ambulance or other emergency services.

## Project structure

```text
SafeAlert_Advanced/
├── main.py
├── requirements.txt
├── README.md
├── run_mac.sh
├── .gitignore
├── templates/
│   ├── base.html
│   ├── landing.html
│   ├── auth.html
│   ├── dashboard.html
│   └── users.html
└── static/
    ├── style.css
    └── app.js
```
