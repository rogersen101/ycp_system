
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile, User


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, raw=False, **kwargs):
    """
    Automatically create a profile for a newly registered user.

    Skip automatic profile creation when Django is loading
    fixture data because the profile is included in the fixture.
    """
    if created and not raw:
        Profile.objects.get_or_create(user=instance)
