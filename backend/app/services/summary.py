def generate(profile: dict) -> tuple[str, list[dict]]:
    experience = profile["experience"]
    lines = [f"Experience: {experience['label']}."]
    if experience["source_line"]:
        lines.append(f"Experience evidence: {experience['source_line']}")
    elif "total_experience_years" in profile["corrections"]:
        lines.append("Experience entered by HR.")
    labels = {
        "not_found": "Not found in resume",
        "unverified": "Unverified",
        "no_readable_text": "Cannot verify - no readable text",
    }
    evidence = []
    for item in profile["matches"]:
        if item["status"] == "matched":
            if item["verification"] == "verified" and item["source_line"]:
                label = "Matched (verified)"
                evidence.append({
                    "id": item["job_skill_id"], "skill_name": item["skill_name"],
                    "source_line": item["source_line"],
                })
            else:
                label = "Unverified"
        else:
            label = labels[item["status"]]
        lines.append(f"{item['skill_name']}: {label}.")
    return "\n".join(lines), evidence
