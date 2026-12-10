TITLE_MIN = 1
TITLE_MAX = 80
DESCRIPTION_MIN = 10
DESCRIPTION_MAX = 500


def validate_report(title, description):
    errors = {}

    if not TITLE_MIN <= len(title) <= TITLE_MAX:
        errors["title"] = f"Title must be between {TITLE_MIN} and {TITLE_MAX} characters."

    if not DESCRIPTION_MIN <= len(description) <= DESCRIPTION_MAX:
        errors["description"] = (
            f"Description must be between {DESCRIPTION_MIN} and {DESCRIPTION_MAX} characters."
        )

    return errors


TYPE_LABEL_MIN = 1
TYPE_LABEL_MAX = 50


def validate_type_label(label):
    errors = {}

    if not TYPE_LABEL_MIN <= len(label) <= TYPE_LABEL_MAX:
        errors["label"] = (
            f"Label must be between {TYPE_LABEL_MIN} and {TYPE_LABEL_MAX} characters."
        )

    return errors


CLIENT_NAME_MIN = 1
CLIENT_NAME_MAX = 100


def validate_client_name(name):
    errors = {}

    if not CLIENT_NAME_MIN <= len(name) <= CLIENT_NAME_MAX:
        errors["name"] = (
            f"Name must be between {CLIENT_NAME_MIN} and {CLIENT_NAME_MAX} characters."
        )

    return errors
