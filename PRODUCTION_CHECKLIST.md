# ResumeAI Production Launch Checklist

## 1. Security & Environment
- [ ] `RESEND_API_KEY` is set in production
- [ ] `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET` are set in production
- [ ] `JWT_SECRET` is changed from the default/dev value
- [ ] `ALLOWED_ORIGINS` correctly points to the production domains
- [ ] Database URL points to the production database (e.g., PostgreSQL instead of SQLite)

## 2. Stripe Configuration
- [ ] Ensure all 3 Stripe products (Monthly, Annual, Lifetime) are created in Stripe Dashboard
- [ ] Ensure Stripe Webhook is pointing to `https://api.resumeai-app.com/api/billing/webhook`
- [ ] Test webhook delivery in Stripe
- [ ] Update frontend `.env.production` with `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY`

## 3. Frontend Checks
- [ ] Build completes without errors (`npm run build`)
- [ ] All mobile responsive design elements work on devices
- [ ] Lighthouse score meets accessibility and performance targets
- [ ] Error boundaries properly catch errors

## 4. Final Walkthrough
- [ ] Create a new account and verify welcome email
- [ ] Complete onboarding flow
- [ ] Upload resume, scan, and view score history
- [ ] Use Humanizer on resume bullet points
- [ ] Test the Resume Builder and verify PDF generation
- [ ] Upgrade to Pro via Stripe checkout and verify receipt of upgrade email
- [ ] Cancel subscription from billing portal and verify account returns to free tier

## 5. Deployment
- [ ] Backend deployed (e.g., Render, Railway, AWS)
- [ ] Frontend deployed (e.g., Vercel, Netlify)
- [ ] DNS configured correctly for frontend and backend domains
