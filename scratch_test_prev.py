from parser import get_recent_job_details
import json

# Mock experience list representing a profile with two companies
# The most recent company (index 0) has a single role starting in May 2026 (Started < 3 months ago)
# The previous company (index 1) has a single role starting in Jan 2023
mock_experiences = [
    {
        "type": "single",
        "title": "Senior Solutions Architect",
        "company": "Google",
        "employment_type": "Full-time",
        "dates": "May 2026 - Present",
        "duration": "1 mo",
        "location": "Mountain View, CA",
        "description": "Leading Cloud migrations..."
    },
    {
        "type": "single",
        "title": "Senior Engineer",
        "company": "Microsoft",
        "employment_type": "Full-time",
        "dates": "Jan 2023 - May 2026",
        "duration": "3 yrs 5 mos",
        "location": "Redmond, WA",
        "description": "Engineered Azure services..."
    }
]

print("=======================================================")
print("SIMULATING RECENT JOB (< 3 MONTHS AGO) WITH PREVIOUS CO")
print("=======================================================")

result = get_recent_job_details(mock_experiences)
print(json.dumps(result, indent=2))

# Verify if fields were correctly extracted
assert result["result"] == "yes"
assert result["company"] == "Google"
assert result["position"] == "Senior Solutions Architect"
assert result["prev_company"] == "Microsoft"
assert result["prev_position"] == "Senior Engineer"
assert result["prev_duration"] == "3 yrs 5 mos"

print("\n>> Test passed successfully! Previous company details extracted perfectly. <<")
print("=======================================================\n")
