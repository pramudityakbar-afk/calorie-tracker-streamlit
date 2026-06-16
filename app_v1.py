import re
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st
from supabase import create_client

st.set_page_config(page_title="Calorie Intake Tracker", layout="wide")

supabase = create_client(
    st.secrets["SUPABASE_URL"],
    st.secrets["SUPABASE_KEY"],
)

if "user" not in st.session_state:
    st.session_state.user = None
if "access_token" not in st.session_state:
    st.session_state.access_token = None
if "refresh_token" not in st.session_state:
    st.session_state.refresh_token = None

# Streamlit reruns the script after every button click.
# We store and restore the Supabase session so Row Level Security still sees auth.uid().
def restore_supabase_session():
    if st.session_state.access_token and st.session_state.refresh_token:
        try:
            supabase.auth.set_session(
                st.session_state.access_token,
                st.session_state.refresh_token,
            )
        except Exception:
            st.session_state.user = None
            st.session_state.access_token = None
            st.session_state.refresh_token = None


def save_supabase_session(auth_result):
    session = getattr(auth_result, "session", None)
    if session:
        st.session_state.access_token = session.access_token
        st.session_state.refresh_token = session.refresh_token


restore_supabase_session()


USERNAME_DOMAIN = "calorietracker.app"


def normalize_username(username: str) -> str:
    username = username.strip().lower()
    username = re.sub(r"[^a-z0-9_.-]", "", username)
    return username


def username_to_email(username: str) -> str:
    clean_username = normalize_username(username)
    return f"{clean_username}@{USERNAME_DOMAIN}"


def sign_up(username: str, password: str):
    clean_username = normalize_username(username)

    if len(clean_username) < 3:
        raise ValueError("Username must contain at least 3 valid characters.")

    if len(password) < 6:
        raise ValueError("Password must contain at least 6 characters.")

    email = username_to_email(clean_username)

    result = supabase.auth.sign_up({
        "email": email,
        "password": password,
    })

    save_supabase_session(result)
    user = result.user

    if user:
        supabase.table("profiles").insert({
            "id": user.id,
            "username": clean_username,
        }).execute()

    return result


def login(username: str, password: str):
    clean_username = normalize_username(username)
    email = username_to_email(clean_username)

    result = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password,
    })

    save_supabase_session(result)
    st.session_state.user = result.user
    return result


def logout():
    supabase.auth.sign_out()
    st.session_state.user = None
    st.session_state.access_token = None
    st.session_state.refresh_token = None
    st.rerun()


def get_profile(user_id: str):
    result = supabase.table("profiles").select("*").eq("id", user_id).execute()
    return result.data[0] if result.data else None


def get_foods(user_id: str):
    result = (
        supabase.table("food_database")
        .select("*")
        .eq("user_id", user_id)
        .order("food_name")
        .execute()
    )
    return result.data


def add_food(user_id: str, food_name: str, kcal: float, protein: float, carbs: float, fat: float):
    supabase.table("food_database").insert({
        "user_id": user_id,
        "food_name": food_name.strip(),
        "kcal_per_100g": kcal,
        "protein_per_100g": protein,
        "carbs_per_100g": carbs,
        "fat_per_100g": fat,
    }).execute()


def delete_food(food_id: str):
    supabase.table("food_database").delete().eq("id", food_id).execute()


def add_meal(user_id: str, food: dict, weight_g: float, meal_type: str, log_date: date):
    factor = weight_g / 100

    calories = factor * float(food["kcal_per_100g"])
    protein = factor * float(food["protein_per_100g"])
    carbs = factor * float(food["carbs_per_100g"])
    fat = factor * float(food["fat_per_100g"])

    supabase.table("calorie_logs").insert({
        "user_id": user_id,
        "food_id": food["id"],
        "food_name": food["food_name"],
        "weight_g": weight_g,
        "calories": calories,
        "protein": protein,
        "carbs": carbs,
        "fat": fat,
        "meal_type": meal_type,
        "date": str(log_date),
    }).execute()


def get_logs(user_id: str):
    result = (
        supabase.table("calorie_logs")
        .select("*")
        .eq("user_id", user_id)
        .order("date", desc=True)
        .execute()
    )
    return result.data


def delete_log(log_id: str):
    supabase.table("calorie_logs").delete().eq("id", log_id).execute()


st.title("Calorie Intake Tracker")

if st.session_state.user is None:
    tab_login, tab_signup = st.tabs(["Login", "Create Account"])

    with tab_login:
        username = st.text_input("Username", key="login_username")
        password = st.text_input("Password", type="password", key="login_password")

        if st.button("Login"):
            try:
                login(username, password)
                st.success("Login successful.")
                st.rerun()
            except Exception as e:
                st.error(f"Login failed: {e}")

    with tab_signup:
        username = st.text_input("Username", key="signup_username")
        password = st.text_input("Password", type="password", key="signup_password")

        st.caption("Use letters, numbers, dot, underscore, or dash. No email is needed.")

        if st.button("Create Account"):
            try:
                sign_up(username, password)
                st.success("Account created. You can now log in with your username.")
            except Exception as e:
                st.error(f"Sign up failed: {e}")

else:
    user = st.session_state.user
    profile = get_profile(user.id)

    if profile:
        st.sidebar.success(f"Logged in as {profile['username']}")
    else:
        st.sidebar.success("Logged in")

    if st.sidebar.button("Logout"):
        logout()

    page = st.sidebar.radio(
        "Menu",
        ["Add Meal", "Food Database", "Today Summary", "Analytics", "History"],
    )

    if page == "Food Database":
        st.header("Food Database")

        with st.form("add_food_form"):
            food_name = st.text_input("Food name")
            kcal = st.number_input("Calories per 100 g", min_value=0.0, step=1.0)
            protein = st.number_input("Protein per 100 g", min_value=0.0, step=0.1)
            carbs = st.number_input("Carbs per 100 g", min_value=0.0, step=0.1)
            fat = st.number_input("Fat per 100 g", min_value=0.0, step=0.1)

            submitted = st.form_submit_button("Save Food")

            if submitted:
                if food_name.strip() and kcal > 0:
                    try:
                        add_food(user.id, food_name, kcal, protein, carbs, fat)
                        st.success("Food saved.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Could not save food: {e}")
                        st.info("If this mentions row-level security or permission denied, log out and log in again after redeploying this fixed version.")
                else:
                    st.warning("Food name and calories are required.")

        foods = get_foods(user.id)

        if foods:
            st.subheader("Saved Foods")
            food_df = pd.DataFrame(foods)
            st.dataframe(food_df, use_container_width=True)

            with st.expander("Delete a food"):
                food_options = {food["food_name"]: food["id"] for food in foods}
                food_to_delete = st.selectbox("Choose food to delete", list(food_options.keys()))
                if st.button("Delete Food"):
                    delete_food(food_options[food_to_delete])
                    st.success("Food deleted.")
                    st.rerun()
        else:
            st.info("No foods saved yet.")

    elif page == "Add Meal":
        st.header("Add Meal")

        foods = get_foods(user.id)

        if not foods:
            st.warning("Please add foods to your database first.")
        else:
            food_names = [food["food_name"] for food in foods]
            selected_name = st.selectbox("Choose food", food_names)

            selected_food = next(food for food in foods if food["food_name"] == selected_name)

            weight_g = st.number_input("Weight eaten (g)", min_value=0.0, step=10.0)
            meal_type = st.selectbox("Meal type", ["Breakfast", "Lunch", "Dinner", "Snack"])
            log_date = st.date_input("Date", value=date.today())

            factor = weight_g / 100

            calories = factor * float(selected_food["kcal_per_100g"])
            protein = factor * float(selected_food["protein_per_100g"])
            carbs = factor * float(selected_food["carbs_per_100g"])
            fat = factor * float(selected_food["fat_per_100g"])

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Calories", f"{calories:.0f} kcal")
            col2.metric("Protein", f"{protein:.1f} g")
            col3.metric("Carbs", f"{carbs:.1f} g")
            col4.metric("Fat", f"{fat:.1f} g")

            if st.button("Save Meal"):
                if weight_g > 0:
                    try:
                        add_meal(user.id, selected_food, weight_g, meal_type, log_date)
                        st.success("Meal saved.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Could not save meal: {e}")
                        st.info("If this mentions row-level security or permission denied, log out and log in again after redeploying this fixed version.")
                else:
                    st.warning("Please input weight.")

    elif page == "Today Summary":
        st.header("Today Summary")

        logs = get_logs(user.id)
        df = pd.DataFrame(logs)

        daily_target = st.number_input("Daily calorie target", min_value=0, value=1800)

        if df.empty:
            st.info("No meals logged yet.")
        else:
            df["date"] = pd.to_datetime(df["date"]).dt.date
            today_df = df[df["date"] == date.today()]

            total_cal = today_df["calories"].sum()
            total_protein = today_df["protein"].sum()
            total_carbs = today_df["carbs"].sum()
            total_fat = today_df["fat"].sum()
            remaining = daily_target - total_cal

            col1, col2, col3, col4, col5 = st.columns(5)
            col1.metric("Calories Today", f"{total_cal:.0f} kcal")
            col2.metric("Remaining", f"{remaining:.0f} kcal")
            col3.metric("Protein", f"{total_protein:.1f} g")
            col4.metric("Carbs", f"{total_carbs:.1f} g")
            col5.metric("Fat", f"{total_fat:.1f} g")

            st.subheader("Today's Meals")
            st.dataframe(today_df, use_container_width=True)

    elif page == "Analytics":
        st.header("Analytics")

        logs = get_logs(user.id)
        df = pd.DataFrame(logs)

        if df.empty:
            st.info("No data yet.")
        else:
            df["date"] = pd.to_datetime(df["date"]).dt.date

            daily = df.groupby("date", as_index=False).agg({
                "calories": "sum",
                "protein": "sum",
                "carbs": "sum",
                "fat": "sum",
            })

            col1, col2 = st.columns(2)

            with col1:
                fig_cal = px.bar(daily, x="date", y="calories", title="Daily Calories")
                st.plotly_chart(fig_cal, use_container_width=True)

            with col2:
                fig_macro = px.line(
                    daily,
                    x="date",
                    y=["protein", "carbs", "fat"],
                    title="Daily Macros",
                )
                st.plotly_chart(fig_macro, use_container_width=True)

    elif page == "History":
        st.header("History")

        logs = get_logs(user.id)

        if logs:
            df = pd.DataFrame(logs)
            st.dataframe(df, use_container_width=True)

            with st.expander("Delete a meal log"):
                df["label"] = df["date"].astype(str) + " - " + df["food_name"] + " - " + df["calories"].round(0).astype(str) + " kcal"
                selected_label = st.selectbox("Choose meal log to delete", df["label"].tolist())
                selected_id = df.loc[df["label"] == selected_label, "id"].iloc[0]
                if st.button("Delete Meal Log"):
                    delete_log(selected_id)
                    st.success("Meal log deleted.")
                    st.rerun()
        else:
            st.info("No history yet.")
