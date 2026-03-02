import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'minesafe_web.settings')
django.setup()

from detection.models import CustomUser

miners_data = [
    ("Tendai", "Dube", "tendai_dube", "EMP001", "TendaiDube1"),
    ("Kelvin", "Mhere", "kelvin_mhere", "EMP002", "KelvinMhere@23"),
    ("John", "Moyo", "john_moyo", "EMP003", "John.Moyo99"),
    ("Grace", "Ndlovu", "grace_ndlovu", "EMP004", "Grace_Ndlovu7"),
    ("Tawanda", "Nkomo", "tawanda_nkomo", "EMP005", "TawandaNk!5"),
    ("Chipo", "Sibanda", "chipo_sibanda", "EMP006", "Chipo.Sib2"),
    ("Kudzai", "Mkhwananzi", "kudzai_mkhwananzi", "EMP007", "KudzaiMk#8"),
    ("Simba", "Khumalo", "simba_khumalo", "EMP008", "SimbaKhu12!"),
    ("Rudo", "Moyo", "rudo_moyo", "EMP009", "Rudo.My4"),
    ("Takunda", "Ncube", "takunda_ncube", "EMP010", "TakundaNc9$"),
    ("Vimbai", "Dlamini", "vimbai_dlamini", "EMP011", "VimbaiDla*7"),
    ("Tinashe", "Ngwenya", "tinashe_ngwenya", "EMP012", "TinasheNg3%"),
    ("Anesu", "Masuku", "anesu_masuku", "EMP013", "AnesuMas6!"),
    ("Tanaka", "Mbele", "tanaka_mbele", "EMP014", "TanakaMbe22"),
    ("Thando", "Moyo", "thando_moyo", "EMP015", "ThandoMy5@"),
    ("Nkosiyabo", "Dube", "nkosiyabo_dube", "EMP016", "NkosiyaboDb1"),
    ("Bongani", "Sibanda", "bongani_sibanda", "EMP017", "BonganiSi77$"),
    ("Ntandoyenkosi", "Ndlovu", "ntandoyenkosi_ndlovu", "EMP018", "NtandoNd3#"),
    ("Mandla", "Mhere", "mandla_mhere", "EMP019", "MandlaMh9*"),
    ("Thembinkosi", "Gumbo", "thembinkosi_gumbo", "EMP020", "ThembiGu4%"),
    ("Sibusiso", "Shumba", "sibusiso_shumba", "EMP021", "SibusisoSh!2"),
    ("Lungile", "Chikwanda", "lungile_chikwanda", "EMP022", "LungileCh8@"),
    ("Dumisani", "Makoni", "dumisani_makoni", "EMP023", "DumisaniMa4#"),
    ("Thabani", "Zvobgo", "thabani_zvobgo", "EMP024", "ThabaniZv7!"),
    ("Tafadzwa", "Ncube", "tafadzwa_ncube", "EMP025", "TafadzwaNc1@"),
    ("Ruvarashe", "Khumalo", "ruvarashe_khumalo", "EMP026", "RuvaKhu23$"),
    ("Munyaradzi", "Sibanda", "munyaradzi_sibanda", "EMP027", "MunyaSi56%"),
    ("Nyasha", "Moyo", "nyasha_moyo", "EMP028", "NyashaMy78*"),
    ("Tatenda", "Nkomo", "tatenda_nkomo", "EMP029", "TatendaNk4!"),
    ("Kudakwashe", "Dlamini", "kudakwashe_dlamini", "EMP030", "KudakwasheDl9#"),
    ("Shingirai", "Ngwenya", "shingirai_ngwenya", "EMP031", "ShingiNg11@"),
    ("Panashe", "Mkhwananzi", "panashe_mkhwananzi", "EMP032", "PanasheMk2$"),
    ("Rumbidzai", "Mbele", "rumbidzai_mbele", "EMP033", "RumbiMb7%"),
    ("Tariro", "Masuku", "tariro_masuku", "EMP034", "TariroMa33!"),
    ("Qinisani", "Moyo", "qinisani_moyo", "EMP035", "QinisaniMy5*"),
]

created = 0
updated = 0

for first, last, username, emp_id, password in miners_data:
    user = CustomUser.objects.filter(username=username).first()

    if user:
        user.first_name = first
        user.last_name = last
        user.employee_id = emp_id
        user.set_password(password)
        user.role = 'miner'
        user.is_active = True
        user.save()
        updated += 1
        print(f"UPDATED: {username} ({emp_id})")
    else:
        CustomUser.objects.create_user(
            username=username,
            password=password,
            first_name=first,
            last_name=last,
            employee_id=emp_id,
            role='miner',
            is_active=True,
        )
        created += 1
        print(f"CREATED: {username} ({emp_id})")

print(f"\nDone. Created: {created}, Updated: {updated}")
print(f"Total miners: {CustomUser.objects.filter(role='miner').count()}")