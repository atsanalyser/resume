from fastapi import APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import os, json
from database import get_db
from models import User
from auth import get_current_user
from services.email_service import send_upgrade_email

router = APIRouter(prefix="/api/billing", tags=["billing"])

def get_stripe():
    import stripe
    stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "")
    if not stripe.api_key or stripe.api_key == "placeholder":
        return None
    return stripe

PLAN_FEATURES = {
    "free": {
        "name": "Free",
        "price_monthly": 0,
        "price_annual": 0,
        "scans_per_month": 3,
        "humanizes_per_month": 3,
        "resumes": 1,
        "cover_letters": 3,
        "applications": 10,
    },
    "pro": {
        "name": "Pro",
        "price_monthly": 19,
        "price_annual": 149,
        "scans_per_month": -1,  # unlimited
        "humanizes_per_month": -1,
        "resumes": -1,
        "cover_letters": -1,
        "applications": -1,
    },
    "lifetime": {
        "name": "Lifetime",
        "price_once": 99,
        "scans_per_month": -1,
        "humanizes_per_month": -1,
        "resumes": -1,
        "cover_letters": -1,
        "applications": -1,
    }
}

class CreateCheckoutRequest(BaseModel):
    plan: str  # "pro_monthly", "pro_annual", "lifetime"
    success_url: Optional[str] = "http://localhost:3000/dashboard?payment=success"
    cancel_url: Optional[str] = "http://localhost:3000/pricing?payment=cancelled"

class CreatePortalRequest(BaseModel):
    return_url: Optional[str] = "http://localhost:3000/dashboard/settings"

@router.get("/plans")
def get_plans():
    return {
        "plans": PLAN_FEATURES,
        "stripe_configured": bool(
            os.getenv("STRIPE_SECRET_KEY") and 
            os.getenv("STRIPE_SECRET_KEY") != "placeholder"
        )
    }

@router.post("/create-checkout")
def create_checkout_session(
    data: CreateCheckoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    stripe = get_stripe()
    
    if not stripe:
        raise HTTPException(
            status_code=503,
            detail={
                "message": "Stripe is not configured",
                "demo_mode": True
            }
        )
    
    price_map = {
        "pro_monthly": os.getenv("STRIPE_PRICE_MONTHLY"),
        "pro_annual": os.getenv("STRIPE_PRICE_ANNUAL"),
        "lifetime": os.getenv("STRIPE_PRICE_LIFETIME"),
    }
    
    price_id = price_map.get(data.plan)
    if not price_id:
        raise HTTPException(status_code=400, detail="Invalid plan")
    
    customer_id = current_user.stripe_customer_id
    if not customer_id:
        customer = stripe.Customer.create(
            email=current_user.email,
            name=current_user.full_name or current_user.email,
            metadata={"user_id": current_user.id}
        )
        customer_id = customer.id
        current_user.stripe_customer_id = customer_id
        db.commit()
    
    is_subscription = data.plan != "lifetime"
    
    session_params = {
        "customer": customer_id,
        "line_items": [{"price": price_id, "quantity": 1}],
        "mode": "subscription" if is_subscription else "payment",
        "success_url": data.success_url + "&session_id={CHECKOUT_SESSION_ID}",
        "cancel_url": data.cancel_url,
        "metadata": {
            "user_id": current_user.id,
            "plan": data.plan
        },
        "allow_promotion_codes": True,
    }
    
    if is_subscription:
        session_params["subscription_data"] = {
            "metadata": {"user_id": current_user.id, "plan": data.plan}
        }
    
    session = stripe.checkout.Session.create(**session_params)
    
    return {
        "checkout_url": session.url,
        "session_id": session.id
    }

@router.post("/create-portal")
def create_customer_portal(
    data: CreatePortalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    stripe = get_stripe()
    
    if not stripe:
        raise HTTPException(status_code=503, detail={"demo_mode": True})
    
    if not current_user.stripe_customer_id:
        raise HTTPException(
            status_code=400, 
            detail="No billing account found. Please subscribe first."
        )
    
    session = stripe.billing_portal.Session.create(
        customer=current_user.stripe_customer_id,
        return_url=data.return_url
    )
    
    return {"portal_url": session.url}

@router.post("/simulate-upgrade")
def simulate_upgrade(
    plan_data: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if get_stripe():
        raise HTTPException(
            status_code=400,
            detail="Simulation not available when Stripe is configured"
        )
    
    plan = plan_data.get("plan", "pro")
    if plan not in ["pro", "lifetime", "free"]:
        raise HTTPException(status_code=400, detail="Invalid plan")
    
    current_user.plan_tier = plan
    db.commit()
    
    try:
        send_upgrade_email(current_user.email, current_user.full_name or current_user.email.split('@')[0], plan)
    except Exception as e:
        print(f"Failed to send simulated upgrade email: {e}")
    
    return {
        "message": f"Simulated upgrade to {plan}",
        "plan_tier": plan,
        "note": "This is a demo upgrade. Configure Stripe for real payments."
    }

@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(None, alias="stripe-signature"),
    db: Session = Depends(get_db)
):
    stripe = get_stripe()
    if not stripe:
        return {"status": "stripe_not_configured"}
    
    payload = await request.body()
    webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    
    try:
        event = stripe.Webhook.construct_event(
            payload, stripe_signature, webhook_secret
        )
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    event_type = event["type"]
    event_data = event["data"]["object"]
    
    print(f"Stripe webhook: {event_type}")
    
    if event_type == "checkout.session.completed":
        await handle_checkout_completed(event_data, db)
    elif event_type == "customer.subscription.updated":
        await handle_subscription_updated(event_data, db)
    elif event_type == "customer.subscription.deleted":
        await handle_subscription_cancelled(event_data, db)
    elif event_type == "invoice.payment_succeeded":
        await handle_payment_succeeded(event_data, db)
    elif event_type == "invoice.payment_failed":
        await handle_payment_failed(event_data, db)
    
    return {"status": "ok"}

async def handle_checkout_completed(session: dict, db: Session):
    user_id = session.get("metadata", {}).get("user_id")
    plan = session.get("metadata", {}).get("plan")
    
    if not user_id:
        customer_id = session.get("customer")
        user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    else:
        user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        return
    
    if plan == "lifetime" and user.plan_tier != "lifetime":
        user.plan_tier = "lifetime"
        try:
            send_upgrade_email(user.email, user.full_name or user.email.split('@')[0], "Lifetime")
        except: pass
    elif plan in ["pro_monthly", "pro_annual"] and user.plan_tier != "pro":
        user.plan_tier = "pro"
        try:
            send_upgrade_email(user.email, user.full_name or user.email.split('@')[0], "Pro")
        except: pass
    
    subscription_id = session.get("subscription")
    if subscription_id:
        user.stripe_subscription_id = subscription_id
    
    db.commit()

async def handle_subscription_updated(subscription: dict, db: Session):
    customer_id = subscription.get("customer")
    user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    
    if not user:
        return
    
    status = subscription.get("status")
    if status == "active":
        user.plan_tier = "pro"
    elif status in ["canceled", "unpaid", "past_due"]:
        if status == "canceled":
            user.plan_tier = "free"
    
    db.commit()

async def handle_subscription_cancelled(subscription: dict, db: Session):
    customer_id = subscription.get("customer")
    user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    
    if not user or user.plan_tier == "lifetime":
        return
    
    user.plan_tier = "free"
    user.stripe_subscription_id = None
    db.commit()

async def handle_payment_succeeded(invoice: dict, db: Session):
    customer_id = invoice.get("customer")
    user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    
    if user and user.plan_tier != "lifetime":
        user.plan_tier = "pro"
        db.commit()

async def handle_payment_failed(invoice: dict, db: Session):
    customer_id = invoice.get("customer")
    user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    if user:
        print(f"Payment failed for {user.email} — grace period active")

@router.get("/status")
def get_billing_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    stripe = get_stripe()
    
    subscription_info = None
    if stripe and current_user.stripe_subscription_id:
        try:
            sub = stripe.Subscription.retrieve(current_user.stripe_subscription_id)
            subscription_info = {
                "status": sub["status"],
                "current_period_end": sub["current_period_end"],
                "cancel_at_period_end": sub["cancel_at_period_end"],
            }
        except:
            pass
    
    plan = PLAN_FEATURES.get(current_user.plan_tier, PLAN_FEATURES["free"])
    
    return {
        "plan_tier": current_user.plan_tier,
        "plan_name": plan["name"],
        "stripe_configured": bool(stripe),
        "subscription": subscription_info,
        "limits": {
            "scans_per_month": plan.get("scans_per_month", 3),
            "humanizes_per_month": plan.get("humanizes_per_month", 3),
            "resumes": plan.get("resumes", 1),
        },
        "usage": {
            "scans_used": current_user.monthly_scan_count,
            "humanizes_used": current_user.monthly_humanize_count,
        }
    }
