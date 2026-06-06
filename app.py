import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date
from supabase import create_client

st.set_page_config(page_title="Calorie Tracker", layout="wide")

supabase = create_client(
    st.secrets["SUPABASE_URL"],
    st.secrets["SUPABASE_KEY"]
)

if "user" not in st.session_state:
    st.session_state.user = None


def sign_up(email, password, username):
    result = supabase.auth.sign_up({
        "email": email,
        "password": password
    })

    user = result.user

    if user:
        supabase.table("profiles").insert({
            "id": user.id,
            "username": username
        }).execute()

    return result


def login(email, password):
    result = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })
    st.session_state.user = result.user
    return result


def logout():
    supabase.auth.sign_out()
    st.session_state.user = None
    st.rerun()


def get_profile(user_id):
    result = supabase.table("profiles").select("*").eq("id", user_id).execute()
    return result.data[0] if result.data else None


def get_foods(user_id):
    result = (
        supabase.table("food_database")
        .select("*")
        .eq("user_id", user_id)
        .order("food_name")
        .execute()
    )
    return result.data


def add_food(user_id, food_name, kcal, protein, carbs, fat):
    supabase.table("food_database").insert({
        "user_id": user_id,
        "food_name": food_name,
        "kcal_per_100g": kcal,
        "protein_per_100g": protein,
        "carbs_per_100g": carbs,
        "fat_per_100g": fat
    }).execute()


def add_meal(user_id, food, weight_g, meal_type, log_date):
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
        "date": str(log_date)
    }).execute()


def delete_meal(log_id):
    supabase.table("calorie_logs").delete().eq("id", log_id).execute()


def get_logs(user_id):
    result = (
        supabase.table("calorie_logs")
        .select("*")
        .eq("user_id", user_id)
        .order("date", desc=True)
        .execute()
    )
    return result.data


st.title("Calorie Intake Tracker")

if st.session_state.user is None:
    tab_login, tab_signup = st.tabs(["Login", "Create Account"])

    with tab_login:
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_password")

        if st.button("Login"):
            try:
                login(email, password)
                st.success("Login successful.")
                st.rerun()
            except Exception as e:
                st.error(f"Login failed: {e}")

    with tab_signup:
        username = st.text_input("Username")
        email = st.text_input("Email", key="signup_email")
        password = st.text_input("Password", type="password", key="signup_password")

        if st.button("Create Account"):
            try:
                sign_up(email, password, username)
                st.success("Account created. Please check your email if confirmation is required.")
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
        ["Add Meal", "Food Database", "Today Summary", "Analytics", "History"]
    )

    if page == "Food Database":
        st.header("Food Database")

        with st.form("add_food_form"):
            food_name = st.text_input("Food name")
            kcal = st.number_input("Calories per 100 g", min_value=0.0)
            protein = st.number_input("Protein per 100 g", min_value=0.0)
            carbs = st.number_input("Carbs per 100 g", min_value=0.0)
            fat = st.number_input("Fat per 100 g", min_value=0.0)

            submitted = st.form_submit_button("Save Food")

            if submitted:
                if food_name and kcal > 0:
                    add_food(user.id, food_name, kcal, protein, carbs, fat)
                    st.success("Food saved.")
                    st.rerun()
                else:
                    st.warning("Food name and calories are required.")

        foods = get_foods(user.id)

        if foods:
            st.subheader("Saved Foods")
            df_foods = pd.DataFrame(foods)
            st.dataframe(
                df_foods[["food_name", "kcal_per_100g", "protein_per_100g", "carbs_per_100g", "fat_per_100g"]],
                use_container_width=True
            )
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
                    add_meal(user.id, selected_food, weight_g, meal_type, log_date)
                    st.success("Meal saved.")
                    st.rerun()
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
            st.dataframe(
                today_df[["date", "meal_type", "food_name", "weight_g", "calories", "protein", "carbs", "fat"]],
                use_container_width=True
            )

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
                "fat": "sum"
            })

            col1, col2 = st.columns(2)

            with col1:
                fig_cal = px.bar(
                    daily,
                    x="date",
                    y="calories",
                    title="Daily Calories"
                )
                st.plotly_chart(fig_cal, use_container_width=True)

            with col2:
                fig_macro = px.line(
                    daily,
                    x="date",
                    y=["protein", "carbs", "fat"],
                    title="Daily Macros"
                )
                st.plotly_chart(fig_macro, use_container_width=True)

    elif page == "History":
        st.header("History")

        logs = get_logs(user.id)

        if logs:
            df = pd.DataFrame(logs)
            st.dataframe(
                df[["date", "meal_type", "food_name", "weight_g", "calories", "protein", "carbs", "fat"]],
                use_container_width=True
            )
        else:
            st.info("No history yet.")
