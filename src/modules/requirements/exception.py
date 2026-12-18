from src.modules.base.exception import NotFoundData


class RequirementNotFound(NotFoundData):
    default_message = "Requirement not found"
