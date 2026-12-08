from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Crée le compte administrateur 'admin' s'il n'existe aucun super-utilisateur"

    def add_arguments(self, parser):
        parser.add_argument("--mot-de-passe", default="admin123")

    def handle(self, *args, **options):
        User = get_user_model()
        if User.objects.filter(is_superuser=True).exists():
            return
        User.objects.create_superuser("admin", "", options["mot_de_passe"])
        self.stdout.write(self.style.WARNING(
            "Compte créé : identifiant 'admin', mot de passe '%s' (à changer dans /admin/)."
            % options["mot_de_passe"]))
