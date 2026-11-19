from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    api_key:          str = "changeme"
    # Start-Admin: wird nur beim allerersten Start angelegt, wenn die Benutzertabelle leer ist.
    # Danach werden Benutzer in der WebUI (Benutzerverwaltung) gepflegt.
    admin_username:   str = "admin"
    admin_password:   str = "admin"
    chrony_conf_path: str = "/etc/chrony/chrony.conf"
    chronyc_path:     str = "/usr/bin/chronyc"
    reload_command:   str = "systemctl reload chrony"
    restart_command:  str = "systemctl restart chrony"

    # Benutzerverwaltung / Sitzungen
    data_dir:           str = "/var/lib/chrony-webui"   # SQLite-DB (app.db), muss für den Service-User beschreibbar sein
    session_ttl_hours:  int = 8
    min_password_len:   int = 8
    ldap_bind_password: str = ""   # nur für den Modus "Service-Account"; im UPN-Modus nicht nötig

    # ACME (interne step-CA)
    acme_sh_path:               str = "/etc/acme/acme.sh"
    acme_ca_url:                str = "https://ca.example.com/acme/acme/directory"
    acme_cert_home:             str = "/etc/acme/certs"
    acme_webroot:               str = "/var/www/chrony-webui"
    acme_email:                 str = "admin@example.com"
    cert_install_dir:           str = "/etc/ssl/chrony-webui"
    cert_deploy_reload_command: str = "systemctl reload nginx"

    class Config:
        env_prefix = "CHRONYWEBUI_"
        env_file = ".env"

settings = Settings()
