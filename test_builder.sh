#!/bin/bash
echo "Register user"
curl -s -X POST http://localhost:8000/api/auth/signup -H "Content-Type: application/json" -d '{"email":"test_builder@example.com","password":"password123","full_name":"Test Builder User"}' > /dev/null

echo "Login user"
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login -H "Content-Type: application/json" -d '{"email":"test_builder@example.com","password":"password123"}' | python3 -c "import sys,json; data=json.load(sys.stdin); print(data.get('access_token', ''))")

echo "TOKEN: ${TOKEN:0:10}..."

echo "Create Resume"
RESUME_ID=$(curl -s -X POST http://localhost:8000/api/resumes/ -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"title":"Test Builder Resume","template_id":"modern","content_json":{}}' | python3 -c "import sys,json; data=json.load(sys.stdin); print(data.get('id', 'FAIL'))")

echo "RESUME ID: $RESUME_ID"

echo "Get Resume"
curl -s http://localhost:8000/api/resumes/$RESUME_ID -H "Authorization: Bearer $TOKEN" | head -c 50

echo ""
echo "Export PDF"
curl -s -X GET http://localhost:8000/api/resumes/$RESUME_ID/export/pdf -H "Authorization: Bearer $TOKEN" -o test_resume.pdf
ls -lh test_resume.pdf

echo "Generate AI Bullets"
curl -s -X POST http://localhost:8000/api/resumes/generate-bullets -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"job_title":"Software Engineer","company":"Google"}' | head -c 100
echo ""
