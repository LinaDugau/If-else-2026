from django.conf import settings
from django.db import models


class MessageThread(models.Model):
    class Kind(models.TextChoices):
        EMPLOYER = "employer", "Работодатель (вакансия)"
        EMPLOYER_DIRECT = "employer_direct", "Работодатель — студент"
        CONTACT = "contact", "Контакт"

    user_a = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_threads_a",
    )
    user_b = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_threads_b",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)

    opportunity = models.ForeignKey(
        "opportunities.Opportunity",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="message_threads",
    )
    application = models.ForeignKey(
        "applications.Application",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="message_threads",
    )
    student_referral = models.ForeignKey(
        "networking.StudentReferral",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="message_threads",
    )

    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    referral_vacancy_link_sent = models.BooleanField(
        default=False,
        help_text="Авто-сообщение со ссылкой на вакансию уже отправлено после ответа работодателя",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user_a", "user_b", "kind"],
                condition=models.Q(kind="contact"),
                name="messaging_thread_unique_contact",
            ),
            models.UniqueConstraint(
                fields=["user_a", "user_b", "kind"],
                condition=models.Q(kind="employer_direct"),
                name="messaging_thread_unique_employer_direct",
            ),
            models.UniqueConstraint(
                fields=["user_a", "user_b", "kind", "opportunity"],
                condition=models.Q(kind="employer"),
                name="messaging_thread_unique_employer_opp",
            ),
        ]
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"{self.kind} {self.user_a_id}-{self.user_b_id}"

    def other_user(self, user):
        return self.user_b if self.user_a_id == user.id else self.user_a


class Message(models.Model):
    thread = models.ForeignKey(
        MessageThread,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_chat_messages",
    )
    body = models.TextField()
    is_read = models.BooleanField(default=False)
    is_html = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.sender_id}: {self.body[:40]}"
