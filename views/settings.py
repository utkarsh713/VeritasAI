
"""Profile & settings. Secrets are never displayed – only integration status."""
import streamlit as st

from auth import authentication as A
from config.settings import get_settings
from utils.helpers import esc
from utils.i18n import LANGS
from utils.image_ocr import available_engines
from utils.ui import (
    get_chatbot,
    get_detector,
    get_storage,
    html,
    refresh_news,
    t,
)
from views._common import card_title


REGIONS = {
    "in": "🇮🇳 India",
    "us": "🇺🇸 United States",
    "gb": "🇬🇧 United Kingdom",
    "au": "🇦🇺 Australia",
    "ca": "🇨🇦 Canada",
}

VOICE = {
    "en-IN": "English (India)",
    "en-US": "English (US)",
    "en-GB": "English (UK)",
    "hi-IN": "हिन्दी (Hindi)",
}


def _badge(ok: bool, yes="Configured", no="Not configured") -> str:
    return (
        f'<span class="badge {"ok" if ok else "warn"}">'
        f'{yes if ok else no}</span>'
    )


def render(user) -> None:
    s = st.session_state
    stg = get_storage()

    tab_p, tab_pref, tab_sys = st.tabs([
        t("set.profile"),
        t("set.preferences"),
        t("set.status"),
    ])

    # PROFILE SETTINGS
    with tab_p, st.container(key="card_set_profile"):
        card_title("👤", t("set.profile"))

        created = (
            user.created_at.strftime("%d %b %Y")
            if user.created_at else "–"
        )

        html(
            f'<div class="kv"><span>{esc(t("set.created"))}</span>'
            f'<span>{esc(created)}</span></div>'
        )

        with st.form("profile_form", border=False):
            name = st.text_input(
                t("set.name"),
                value=user.full_name,
                key="prof_name",
            )
            email = st.text_input(
                t("set.email"),
                value=user.email,
                key="prof_email",
            )
            ok = st.form_submit_button(
                t("common.save"),
                type="primary",
            )

        if ok:
            res = A.update_profile(stg, user.id, name, email)

            if res.ok:
                res.user.preferences = user.preferences
                s.auth_user = res.user
                st.success(t("set.saved"))
                st.rerun()
            else:
                for msg in res.errors.values():
                    st.error(msg)

        with st.expander(t("set.password")):
            with st.form("pw_form", border=False, clear_on_submit=True):
                cur = st.text_input(
                    "Current password",
                    type="password",
                )
                new = st.text_input(
                    "New password",
                    type="password",
                )
                cf = st.text_input(
                    t("auth.confirm"),
                    type="password",
                )
                go = st.form_submit_button(t("set.password"))

            if go:
                res = A.change_password(
                    stg, user.id, cur, new, cf
                )

                if res.ok:
                    st.success("Password updated.")
                else:
                    for msg in res.errors.values():
                        st.error(msg)

    # PREFERENCES SETTINGS
    with tab_pref, st.container(key="card_set_pref"):
        card_title("🎛️", t("set.preferences"))

        p = user.preferences or {}

        lang_default = p.get("language", "en")
        if lang_default not in LANGS:
            lang_default = "en"

        theme_default = p.get("theme", "light")
        if theme_default not in ("dark", "light"):
            theme_default = "light"

        region_default = p.get("news_region", "in")
        if region_default not in REGIONS:
            region_default = "in"

        voice_default = p.get("voice_lang", "en-IN")
        if voice_default not in VOICE:
            voice_default = "en-IN"

        theme_key = f"pref_theme_{user.id}"

        def _save_theme():
            selected = s.get(theme_key, theme_default)
            prefs = {
                **(user.preferences or {}),
                "theme": selected,
            }
            try:
                A.save_preferences(stg, user.id, prefs)
                user.preferences = prefs
                s.auth_user = user
                s.theme = selected
                s.theme_save_error = False
            except Exception:
                s.theme_save_error = True

        st.radio(
            t("set.theme"),
            ["dark", "light"],
            index=0 if theme_default == "dark" else 1,
            horizontal=True,
            format_func=lambda k: t(
                "set.dark" if k == "dark" else "set.light"
            ),
            key=theme_key,
            on_change=_save_theme,
        )

        if s.get("theme_save_error", False):
            st.error("Unable to save theme preference. Please check the database connection.")

        with st.form("pref_form", border=False):
            lang = st.selectbox(
                t("set.language"),
                list(LANGS),
                index=list(LANGS).index(lang_default),
                format_func=lambda k: LANGS[k],
            )

            region = st.selectbox(
                t("set.region"),
                list(REGIONS),
                index=list(REGIONS).index(region_default),
                format_func=lambda k: REGIONS[k],
            )

            notif = st.checkbox(
                t("set.notifications"),
                value=bool(p.get("notifications", True)),
            )

            voice = st.selectbox(
                t("set.voice"),
                list(VOICE),
                index=list(VOICE).index(voice_default),
                format_func=lambda k: VOICE[k],
            )

            saved = st.form_submit_button(
                t("common.save"),
                type="primary",
            )

        if lang == "hi":
            st.caption(
                "ℹ️ Hindi translates menus, labels and messages. "
                "Detection explanations and VERA's answers stay in English, "
                "and Hindi detection accuracy is not validated."
            )

        if saved:
            prefs = {
                "language": lang,
                "theme": s.get(theme_key, theme_default),
                "news_region": region,
                "notifications": notif,
                "voice_lang": voice,
            }

            try:
                A.save_preferences(stg, user.id, prefs)

                # Update user preferences and session state.
                user.preferences = {
                    **(user.preferences or {}),
                    **prefs,
                }
                s.auth_user = user

                s.lang = lang
                s.theme = prefs["theme"]
                s.news_country = region
                s.notif_enabled = notif
                s.voice_lang = voice

                refresh_news()

                st.success("Preferences saved successfully.")
                st.rerun()

            except Exception:
                st.error(
                    "Unable to save preferences. "
                    "Please check the database connection."
                )
                raise

    # SYSTEM STATUS
    with tab_sys, st.container(key="card_set_sys"):
        card_title("🧰", t("set.status"))

        cfg = get_settings()
        ds = stg.status
        ml = get_detector().ml.summary()
        engines = available_engines()
        chatbot = get_chatbot()

        html(f"""
        <div class="kv">
            <span>Database</span>
            <span class="badge {
                'ok' if ds.ok and not ds.fallback
                else 'warn' if ds.ok else 'bad'
            }">{esc(ds.label)}</span>
        </div>
        <div class="kv">
            <span>Target</span>
            <span style="font-family:var(--font-mono);font-size:12px">
                {esc(ds.target or '–')}
            </span>
        </div>
        <div class="kv">
            <span>NewsAPI</span>
            {_badge(cfg.has_news_api, "Key set", "No key (RSS fallback)")}
        </div>
        <div class="kv">
            <span>VERA (Gemini AI)</span>
            {_badge(
                chatbot.online_available,
                "Online • " + chatbot.provider,
                "Offline mode"
            )}
        </div>
        <div class="kv">
            <span>Fact-check API</span>
            {_badge(bool(cfg.factcheck_api_key), "Key set", "Not configured")}
        </div>
        <div class="kv">
            <span>Password-reset e-mail (SMTP)</span>
            {_badge(
                cfg.smtp_configured,
                "Configured",
                "Dev-log only" if cfg.is_development else "Not configured"
            )}
        </div>
        <div class="kv">
            <span>OCR engine</span>
            {_badge(bool(engines), ", ".join(engines) or "", "Not installed")}
        </div>
        <div class="kv">
            <span>Detector</span>
            <span class="badge {'ok' if ml['available'] else 'warn'}">
                {'Hybrid (trained model)' if ml['available'] else 'Heuristic'}
            </span>
        </div>
        """)

        if ds.fallback:
            html(
                '<div class="notice warn" style="margin-top:12px">'
                'MySQL is unavailable — using the SQLite fallback. '
                f'{esc(ds.mysql_error or "")}</div>'
            )

        st.button(
            "↻ Retry database connection",
            key="set_reconnect",
            on_click=stg.connect,
        )

        st.caption(
            "API keys and passwords are never shown here; "
            "they are read from the server's .env file."
        )
