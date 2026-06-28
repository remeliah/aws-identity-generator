# AWS IAM Identity Center UI Map

End-to-end mapping via Playwright (2026-06-28).

## Flow

```
https://view.awsapps.com/start/#/
  → redirects to us-east-1.signin.aws/platform/d-9067642ac7/login?workflowStateHandle=<dynamic>
  → fill email → click "Continue"
  → profile.aws.amazon.com/?workflowID=<dynamic>#/signup/start?workflowID=<dynamic>
  → fill name → click "Continue"
  → email verification page (6-digit input)
  → type code → click "Continue"
  → us-east-1.signin.aws/platform/d-9067642ac7/signup?registrationCode=<dynamic>&state=<dynamic>
  → fill password + confirm password → click "Continue"
  → view.awsapps.com/start/#/workflowResultHandle (success page)
```

## Selectors

### 1. Initial Login Page (`us-east-1.signin.aws/platform/d-9067642ac7/login`)
- **URL pattern**: `https://us-east-1.signin.aws/platform/d-9067642ac7/login?workflowStateHandle=`
- **Email input**: `input[aria-labelledby*="formField"][type="email"]`
  - Placeholder: `username@example.com`
  - Attributes: `autocomplete="username"`, `autocorrect="off"`, `autocapitalize="off"`
  - CSS class pattern: `awsui_input_*`
- **Continue button**: `button[data-testid="test-primary-button"][type="submit"]`
  - Contains: `<span class="awsui_content_* awsui_label_*">Continue</span>`
  - Attributes: `data-analytics-funnel-value`, `data-analytics-performance-mark`

### 2. Name Input Page (`profile.aws.amazon.com/?workflowID=<dynamic>#/signup/start`)
- **URL pattern**: `https://profile.aws.amazon.com/?workflowID=`
- **Name input**: `input[aria-labelledby*="formField"][type="text"]`
  - Placeholder: `Maria José Silva`
  - Attributes: `autocomplete="on"`
  - CSS class pattern: `awsui_input_*`
- **Continue button**: `button[data-testid="signup-next-button"][type="submit"]`
  - Contains: `<span class="awsui_content_* awsui_label_*">Continue</span>`
  - CSS class pattern: `awsui_button_* awsui_variant-primary_*`

### 3. Email Verification Page
- **Verification code input**: `input[aria-labelledby*="formField"][type="text"]`
  - Placeholder: `6-digit`
  - Attributes: `autocomplete="on"`
  - CSS class pattern: `awsui_input_*`
- **Continue button**: `button[data-testid="email-verification-verify-button"][type="submit"]`
  - Contains: `<span class="awsui_content_* awsui_label_*">Continue</span>`
  - CSS class pattern: `awsui_button_* awsui_variant-primary_*`

### 4. Password Creation Page (`us-east-1.signin.aws/platform/d-9067642ac7/signup`)
- **URL pattern**: `https://us-east-1.signin.aws/platform/d-9067642ac7/signup?registrationCode=`
- **Password input**: `input[aria-labelledby*="formField"][type="password"][autocomplete="off"]`
  - Placeholder: `Enter password`
  - First password field
  - CSS class pattern: `awsui_input_*`
- **Confirm password input**: `input[aria-labelledby*="formField"][type="password"][autocomplete="off"]`
  - Placeholder: `Re-enter password`
  - Second password field
  - CSS class pattern: `awsui_input_*`
- **Continue button**: `button[type="submit"]` containing "Continue" text
  - CSS class pattern: `awsui_button_* awsui_variant-primary_*`

### 5. Success Page (`view.awsapps.com/start/#/workflowResultHandle`)
- **URL pattern**: `https://view.awsapps.com/start/#/workflowResultHandle?state=`
- **Completion indicator**: URL contains `workflowResultHandle` parameter

## Verification Email

- **Sender**: AWS Identity Center or AWS Notifications
- **Subject**: Contains "verification" or "code" (varies by region/config)
- **Code location**: 6-digit numeric code in email body
- **Regex (flexible)**: `\b(\d{6})\b` or more specific pattern based on email format
- **Filter**: Must check `internalDate > request_time_ms` to avoid stale codes
- **Filter**: Must check recipient matches signup email variant

## Key Notes

1. **Dynamic IDs**: All workflow handles, state tokens, and registration codes are dynamically generated per session
2. **Email verification**: 6-digit code must be retrieved via Gmail API within time window
3. **Password requirements**: AWS typically requires 8+ chars with mix of uppercase, lowercase, numbers, symbols
4. **Session timeout**: Workflow states expire after inactivity (typically 15-30 minutes)
5. **Proxy support**: Must pass proxy config to Playwright browser context
6. **Redirect detection**: Use URL pattern matching, not page title (AWS pages may have generic titles)
7. **Wait strategy**: Use explicit waits for navigation and element visibility (AWS UI may load progressively)
8. **Error handling**: AWS may show inline error messages for invalid input (check for error attributes like `aria-invalid="true"`)

## Selector Strategy

AWS UI uses CloudScape/AWSUI design system with:
- Dynamic class names (hashed suffixes change between builds)
- Stable `data-testid` attributes for key elements
- `aria-labelledby` attributes linking to label elements
- Form field IDs with timestamps (e.g., `formField14-1782627122086-9111`)

**Recommended selector priority**:
1. `data-testid` (most stable)
2. `aria-labelledby` patterns
3. `type` + `placeholder` combination
4. CSS class prefixes (e.g., `awsui_button_*`)
5. Text content (e.g., button labels)
