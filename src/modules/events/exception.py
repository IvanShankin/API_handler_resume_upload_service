from src.modules.base.exception import InfrastructureException


class EventPublishError(InfrastructureException):
    default_message = "Failed to publish event to Kafka"


class EventConsumeError(InfrastructureException):
    default_message = "Failed to consume event from Kafka"
