WELCOME_EMAIL_SUBJECT = "Welcome to BoardGame Hub — please verify your email 🎉"

WELCOME_EMAIL_BODY = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Welcome</title>
  <style>
    body {{
      font-family: Arial, sans-serif;
      background-color: #f4f4f4;
      margin: 0;
      padding: 0;
    }}
    .container {{
      max-width: 600px;
      margin: 40px auto;
      background-color: #ffffff;
      border-radius: 8px;
      overflow: hidden;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
    }}
    .header {{
      background-color: #1a1a2e;
      padding: 32px;
      text-align: center;
    }}
    .header h1 {{
      color: #ffffff;
      font-size: 26px;
      margin: 0;
    }}
    .body {{
      padding: 32px;
      color: #333333;
      line-height: 1.7;
    }}
    .body h2 {{
      font-size: 20px;
      margin-top: 0;
    }}
    .cta-button {{
      display: inline-block;
      margin-top: 24px;
      padding: 12px 28px;
      background-color: #4f46e5;
      color: #ffffff !important;
      text-decoration: none;
      border-radius: 6px;
      font-weight: bold;
      font-size: 15px;
    }}
    .expiry-note {{
      margin-top: 20px;
      font-size: 13px;
      color: #888888;
    }}
    .footer {{
      background-color: #f0f0f0;
      text-align: center;
      padding: 16px;
      font-size: 12px;
      color: #888888;
    }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>BoardGame Hub</h1>
    </div>
    <div class="body">
      <h2>Hey {nickname}, welcome aboard! 👋</h2>
      <p>
        We're thrilled to have you with us. Your account has been successfully
        created — there's just one more step before you can start: please verify
        your email address by clicking the button below.
      </p>
      <p>
        If you have any questions or need help, feel free to reach out to our
        support team at any time — we're always happy to help.
      </p>
      <a href="{verification_url}" class="cta-button">Verify my email →</a>
      <p class="expiry-note">⏳ This link will expire in 24 hours.</p>
    </div>
    <div class="footer">
      © 2025 Kranather · You received this email because you signed up on our platform.<br/>
      If you didn't create an account, you can safely ignore this email.
    </div>
  </div>
</body>
</html>
"""