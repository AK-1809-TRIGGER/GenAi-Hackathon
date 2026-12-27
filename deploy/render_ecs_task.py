"""Fill an ECS task-definition template locally; does not contact AWS."""
import argparse
import json
from pathlib import Path
import re

TEMPLATE = Path(__file__).with_name("ecs-task-definition.json")

def render(image, execution_role, region, log_group):
    # Prevent accidental cross-account registry domains being replaced with arbitrary URLs.
    ecr = r"[0-9]{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/[a-z0-9_./-]+(?:@[a-z0-9]+:[a-f0-9]{64}|:[A-Za-z0-9_.-]+)"
    if not re.fullmatch(ecr, image) or image.endswith(":latest"):
        raise ValueError("Use a private ECR image URI with an explicit release tag or digest; not latest")
    if not re.fullmatch(r"arn:aws:iam::[0-9]{12}:role/[A-Za-z0-9_+=,.@/-]+", execution_role):
        raise ValueError("Use a standard AWS IAM execution-role ARN")
    if not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]+)+-\d", region):
        raise ValueError("Invalid AWS Region")
    if not re.fullmatch(r"[A-Za-z0-9_./#-]{1,512}", log_group):
        raise ValueError("Invalid CloudWatch log group name")
    task = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    task["executionRoleArn"] = execution_role
    container = task["containerDefinitions"][0]
    container["image"] = image
    options = container["logConfiguration"]["options"]
    options["awslogs-group"], options["awslogs-region"] = log_group, region
    return task

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--execution-role", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--log-group", required=True)
    args = parser.parse_args()
    try:
        task = render(args.image, args.execution_role, args.region, args.log_group)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(task, indent=2))

if __name__ == "__main__":
    main()
