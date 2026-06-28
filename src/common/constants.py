"""AWS Identity Center constants and selectors."""

# AWS Identity Center URLs
START_URL = "https://view.awsapps.com/start/#/"

# URL patterns for navigation detection
SIGNIN_PLATFORM_PATTERN = "signin.aws/platform"
PROFILE_AWS_PATTERN = "profile.aws.amazon.com"
SIGNUP_REGISTRATION_PATTERN = "signup?registrationCode="

# Selectors
# Email input page
EMAIL_INPUT_SELECTOR = 'input[type="email"][aria-labelledby*="formField"]'
EMAIL_CONTINUE_BUTTON = 'button[data-testid="test-primary-button"][type="submit"]'

# Name input page
NAME_INPUT_SELECTOR = 'input[type="text"][aria-labelledby*="formField"]'
NAME_CONTINUE_BUTTON = 'button[data-testid="signup-next-button"][type="submit"]'

# Verification page
VERIFICATION_INPUT_SELECTOR = 'input[placeholder="6-digit"]'
VERIFICATION_CONTINUE_BUTTON = (
    'button[data-testid="email-verification-verify-button"][type="submit"]'
)

# Password page
PASSWORD_INPUT_SELECTOR = 'input[type="password"][aria-labelledby*="formField"]'
PASSWORD_CONTINUE_BUTTON = 'button[type="submit"]:has-text("Continue")'

# Gmail search query components
GMAIL_SENDER = "signin.aws"
GMAIL_SUBJECT_KEYWORDS = "verify OR verification OR code"

# Verification code pattern
VERIFICATION_CODE_PATTERN = r"\b(\d{6})\b"
