import os

import streamlit as st
from dotenv import load_dotenv
from streamlit_cookies_manager import EncryptedCookieManager

from api_client import JobHunterAPI, APIError


load_dotenv()


def initialize_session():

    cookies = EncryptedCookieManager(
        prefix="multi_agent_job_hunter/",
        password=os.environ["COOKIE_SECRET"],
    )

    if not cookies.ready():
        st.stop()

    token = (
        st.session_state.get("session_token")
        or cookies.get("session_token")
    )

    if token:
        try:
            api = JobHunterAPI(token)
            user_data = api.get_user_data()

            if not isinstance(user_data, dict):
                raise APIError("Invalid user data returned.")

            if not user_data.get("user_id"):
                raise APIError("User ID missing from response.")

            return token, user_data

        except APIError as exc:
            if exc.status_code != 401:
                raise

            st.session_state.session_token = None
            st.session_state.user_data = None

            if "session_token" in cookies:
                del cookies["session_token"]
                cookies.save()

    api = JobHunterAPI()

    session = api.create_session()
    token = session["session_token"]

    user_data = api.get_user_data()

    if not isinstance(user_data, dict):
        raise APIError("Invalid user data returned.")

    if not user_data.get("user_id"):
        raise APIError("User ID missing from response.")

    cookies["session_token"] = token
    cookies.save()

    return token, user_data