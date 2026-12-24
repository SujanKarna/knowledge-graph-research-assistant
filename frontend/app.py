
import streamlit as st
import textwrap

from graph.queries import get_dataset_statistics
from langchain.messages import (
    HumanMessage,
    AIMessage,
    ToolMessage
)
from agent.graph import research_agent

# =========================================================
# 1. PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Research Assistant",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =========================================================
# 2. SESSION STATE
# =========================================================

if "nav_page" not in st.session_state:
    st.session_state.nav_page = "Home"

if "selected_task" not in st.session_state:
    st.session_state.selected_task = "Find Papers"


def open_workspace(task):
    st.session_state.selected_task = task
    st.session_state.nav_page = "Research Workspace"

if "agent_messages" not in st.session_state:
    st.session_state.agent_messages = []


# =========================================================
# 3. HTML RENDERING HELPER
# =========================================================

def render_html(content):
    """Render HTML directly without Markdown code-block parsing."""
    st.html(textwrap.dedent(content).strip())

@st.cache_data(ttl=300)
def load_dataset_statistics():
    return get_dataset_statistics()
# =========================================================
# 4. CUSTOM CSS
# =========================================================

render_html("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Playfair+Display:wght@500;600;700&display=swap');

:root {
    --ink: #20283D;
    --navy: #283650;
    --muted: #788195;
    --paper: #F7F7F4;
    --line: #E8E9E5;
}

.stApp {
    background: var(--paper);
    color: var(--ink);
    font-family: 'DM Sans', sans-serif;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    max-width: 1220px;
    padding-top: 1.6rem;
    padding-bottom: 3rem;
}

/* SIDEBAR */

section[data-testid="stSidebar"] {
    background: #F0F0EC;
    border-right: 1px solid #E5E6E1;
}

section[data-testid="stSidebar"] .block-container {
    padding-top: 2rem;
}

.brand-row {
    display: flex;
    align-items: center;
    gap: 11px;
}

.brand-mark {
    width: 35px;
    height: 35px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #293650;
    color: white;
    border-radius: 11px;
    font-size: 19px;
}

.brand-name {
    font-family: 'Playfair Display', serif;
    font-size: 25px;
    font-weight: 700;
    color: #20283D;
}

.sidebar-caption {
    color: #9298A5;
    font-size: 10px;
    letter-spacing: 1.7px;
    margin-top: 9px;
}

.sidebar-section {
    color: #6D7581;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.2px;
    margin-top: 12px;
    margin-bottom: 10px;
}

.sidebar-info {
    background: #E6E9E5;
    border-radius: 12px;
    padding: 14px;
    color: #66716B;
    font-size: 12px;
    line-height: 1.7;
}

/* HERO */

.hero {
    position: relative;
    overflow: hidden;
    background: linear-gradient(
        115deg,
        #25334D 0%,
        #394A69 58%,
        #657998 100%
    );
    border-radius: 25px;
    padding: 46px 44px 43px;
    min-height: 255px;
    box-shadow: 0 15px 38px rgba(34, 48, 73, .12);
    margin-bottom: 32px;
}

.hero-decoration {
    position: absolute;
    right: 45px;
    top: 4px;
    font-size: 145px;
    line-height: 1;
    color: rgba(255,255,255,.07);
    pointer-events: none;
}

.hero-tag {
    display: inline-block;
    border: 1px solid rgba(255,255,255,.27);
    background: rgba(255,255,255,.09);
    color: #FFFFFF;
    border-radius: 30px;
    padding: 7px 13px;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1.5px;
    margin-bottom: 20px;
}

.hero-title {
    position: relative;
    z-index: 1;
    font-family: 'Playfair Display', serif;
    font-size: clamp(36px, 4.8vw, 54px);
    line-height: 1.13;
    font-weight: 600;
    color: #FFFFFF;
    max-width: 720px;
}

.hero-text {
    position: relative;
    z-index: 1;
    color: #DCE3EF;
    font-size: 14px;
    line-height: 1.8;
    max-width: 620px;
    margin-top: 16px;
}

/* RESEARCH INTRODUCTION */

.intro {
    padding: 2px 3px 22px;
}

.intro-label {
    color: #8490A6;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.8px;
    margin-bottom: 9px;
}

.intro-text {
    color: #667184;
    font-size: 14px;
    line-height: 1.9;
    max-width: 1000px;
}

/* DATASET CARD */

.dataset-card {
    background: linear-gradient(135deg, #FFFFFF 0%, #F9FAFC 100%);
    border: 1px solid #E5E8ED;
    border-radius: 20px;
    padding: 27px 28px 25px;
    box-shadow: 0 8px 26px rgba(33,43,64,.045);
    margin-bottom: 38px;
}

.dataset-heading {
    font-family: 'Playfair Display', serif;
    font-size: 25px;
    font-weight: 600;
    color: #293650;
    margin-bottom: 5px;
}

.dataset-description {
    font-size: 12px;
    color: #8A92A1;
    line-height: 1.7;
    margin-bottom: 22px;
}

.dataset-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 13px;
}

.dataset-item {
    background: #F5F6F8;
    border: 1px solid #EBEDF0;
    border-radius: 13px;
    padding: 16px;
    min-height: 88px;
}

.dataset-value {
    color: #293650;
    font-size: 17px;
    font-weight: 700;
    margin-bottom: 6px;
}

.dataset-label {
    color: #858D9C;
    font-size: 11px;
    line-height: 1.6;
}

.topic-heading {
    color: #39465D;
    font-size: 12px;
    font-weight: 700;
    margin-top: 23px;
    margin-bottom: 9px;
}

.topic-tag {
    display: inline-block;
    background: #EEF0F4;
    color: #536078;
    border: 1px solid #E5E8ED;
    border-radius: 20px;
    padding: 6px 11px;
    font-size: 10px;
    margin: 3px 3px 3px 0;
}

/* FEATURE SECTION */

.section-heading {
    font-family: 'Playfair Display', serif;
    color: var(--ink);
    font-size: 27px;
    font-weight: 600;
    margin-bottom: 4px;
}

.section-subtitle {
    color: var(--muted);
    font-size: 13px;
    margin-bottom: 20px;
}

.feature-card {
    background: #FFFFFF;
    border: 1px solid #E8E9E6;
    border-radius: 17px;
    padding: 23px 21px;
    min-height: 184px;
    transition: all .2s ease;
}

.feature-card:hover {
    transform: translateY(-3px);
    border-color: #D7DCE4;
    box-shadow: 0 12px 28px rgba(32,44,61,.07);
}

.feature-icon {
    width: 43px;
    height: 43px;
    border-radius: 13px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 20px;
    margin-bottom: 18px;
}

.feature-title {
    color: #29344A;
    font-weight: 700;
    font-size: 16px;
    margin-bottom: 8px;
}

.feature-description {
    color: #858D9C;
    font-size: 12px;
    line-height: 1.75;
}

/* BUTTONS */

div.stButton > button {
    background: #283650;
    color: #FFFFFF;
    border: 1px solid #283650;
    border-radius: 10px;
    min-height: 44px;
    font-size: 13px;
    font-weight: 600;
    transition: all .2s ease;
}

div.stButton > button:hover {
    background: #526785;
    color: #FFFFFF;
    border-color: #526785;
    transform: translateY(-1px);
}

/* WORKSPACE */

.workspace-header {
    background: linear-gradient(120deg, #25334D, #526987);
    border-radius: 19px;
    padding: 27px 30px;
    color: white;
    margin-bottom: 24px;
}

.workspace-eyebrow {
    color: #D5DFEC;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.7px;
    margin-bottom: 10px;
}

.workspace-title {
    font-family: 'Playfair Display', serif;
    color: white;
    font-size: 32px;
    margin-bottom: 7px;
}

.workspace-description {
    color: #DFE6EF;
    font-size: 13px;
    line-height: 1.7;
}

.workspace-panel {
    background: #FFFFFF;
    border: 1px solid #E8E9E6;
    border-radius: 18px;
    padding: 25px;
    margin-top: 12px;
}

.workspace-note {
    background: #F0F3F6;
    border: 1px solid #E4E9EF;
    border-radius: 11px;
    padding: 14px 16px;
    color: #64748B;
    font-size: 12px;
    line-height: 1.7;
    margin-top: 20px;
}

div[data-testid="stTextInput"] input {
    border: 1px solid #E2E5E9;
    border-radius: 10px;
    background: #FCFCFB;
    min-height: 45px;
}

div[data-testid="stTextInput"] input:focus {
    border-color: #8298B3;
    box-shadow: 0 0 0 1px #8298B3;
}

div[data-testid="stRadio"] label {
    font-size: 13px;
    color: #4F5C70;
}

/* FOOTER */

.footer {
    border-top: 1px solid #E8E9E5;
    margin-top: 42px;
    padding-top: 18px;
    color: #9AA0AA;
    font-size: 10px;
    letter-spacing: 1px;
    text-align: center;
}

/* RESPONSIVE */

@media (max-width: 700px) {
    .hero {
        padding: 30px 24px;
        min-height: auto;
    }

    .hero-decoration {
        right: 15px;
        font-size: 85px;
    }

    .dataset-card {
        padding: 20px 17px;
    }

    .dataset-grid {
        grid-template-columns: 1fr;
    }
}
</style>
""")


# =========================================================
# 5. SIDEBAR
# =========================================================

with st.sidebar:

    render_html("""
    <div class="brand-row">
        <div class="brand-mark">✦</div>
        <div class="brand-name">Research</div>
    </div>

    <div class="sidebar-caption">
        YOUR ACADEMIC WORKSPACE
    </div>
    """)

    st.write("")
    st.divider()

    render_html("""
    <div class="sidebar-section">MENU</div>
    """)

    st.radio(
        "Navigation",
        options=["Home", "Research Workspace"],
        key="nav_page",
        label_visibility="collapsed"
    )

    st.divider()

    render_html("""
    <div class="sidebar-section">ABOUT</div>

    <div class="sidebar-info">
        <b>Knowledge-powered discovery</b><br>
        Explore academic publications and uncover
        meaningful connections across research topics.
    </div>
    """)

    st.write("")
    st.caption("Research Assistant · 2026")


# =========================================================
# 6. HOME PAGE
# =========================================================

if st.session_state.nav_page == "Home":

    # HERO

    render_html("""
    <div class="hero">

        <div class="hero-decoration">✳</div>

        <div class="hero-tag">
            ✦ &nbsp; INTELLIGENT RESEARCH DISCOVERY
        </div>

        <div class="hero-title">
            Your next research<br>
            discovery starts here.
        </div>

        <div class="hero-text">
            Explore scientific literature, uncover meaningful
            connections, and navigate academic knowledge
            through an intelligent research assistant.
        </div>

    </div>
    """)

    
    # DATASET CARD

    try:
        statistics = load_dataset_statistics()

        paper_count = f"{statistics['paper_count']:,}"
        author_count = f"{statistics['author_count']:,}"
        topic_count = f"{statistics['topic_count']:,}"

        first_year = statistics["first_year"]
        last_year = statistics["last_year"]

        if first_year is not None and last_year is not None:
            year_range = f"{first_year}–{last_year}"

            # 2026 collection is incomplete.
            if last_year == 2026:
                year_range += "*"
        else:
            year_range = "Unavailable"

    except Exception:
        paper_count = "Unavailable"
        author_count = "Unavailable"
        topic_count = "Unavailable"
        year_range = "Unavailable"

        st.warning(
            "Dataset statistics could not be loaded from Neo4j."
        )

    render_html(f"""
    <div class="dataset-card">

        <div class="dataset-heading">
            What makes up our dataset?
        </div>

        <div class="dataset-description">
            A closer look at the scholarly collection behind
            your research discovery.
        </div>

        <div class="dataset-grid">

            <div class="dataset-item">
                <div class="dataset-value">{paper_count}</div>
                <div class="dataset-label">Research publications</div>
            </div>

            <div class="dataset-item">
                <div class="dataset-value">{year_range}</div>
                <div class="dataset-label">Publication year coverage</div>
            </div>

            <div class="dataset-item">
                <div class="dataset-value">{author_count}</div>
                <div class="dataset-label">Researchers and authors</div>
            </div>

            <div class="dataset-item">
                <div class="dataset-value">{topic_count}</div>
                <div class="dataset-label">Research topics</div>
            </div>

        </div>

        <div class="topic-heading">Main subject areas</div>

        <span class="topic-tag">Knowledge Graphs</span>
        <span class="topic-tag">KG Reasoning</span>
        <span class="topic-tag">KG Embeddings</span>
        <span class="topic-tag">KG + LLMs</span>
        <span class="topic-tag">GraphRAG</span>
        <span class="topic-tag">AI Agents</span>
        <span class="topic-tag">Knowledge Memory</span>

        <div class="dataset-description" style="margin-top:15px;margin-bottom:0;">
            * The 2026 publication collection is incomplete.
        </div>

    </div>
    """)


    # FEATURE SECTION

    render_html("""
    <div class="section-heading">Explore your workspace</div>
    <div class="section-subtitle">
        Everything you need to navigate academic research.
    </div>
    """)

    col1, col2, col3 = st.columns(3, gap="medium")

    with col1:

        render_html("""
        <div class="feature-card">
            <div class="feature-icon"
                 style="background:#EAE8F7;color:#716A9D;">
                ⌕
            </div>
            <div class="feature-title">Find Papers</div>
            <div class="feature-description">
                Search scholarly publications and discover
                research relevant to your interests.
            </div>
        </div>
        """)

        st.write("")

        st.button(
            "Explore papers →",
            key="home_find_papers",
            use_container_width=True,
            on_click=open_workspace,
            args=("Find Papers",)
        )

    with col2:

        render_html("""
        <div class="feature-card">
            <div class="feature-icon"
                 style="background:#E6F0E9;color:#62836E;">
                ▤
            </div>
            <div class="feature-title">Paper Details</div>
            <div class="feature-description">
                Understand publications, authors, abstracts,
                and research information.
            </div>
        </div>
        """)

        st.write("")

        st.button(
            "View details →",
            key="home_paper_details",
            use_container_width=True,
            on_click=open_workspace,
            args=("Paper Details",)
        )

    with col3:

        render_html("""
        <div class="feature-card">
            <div class="feature-icon"
                 style="background:#F8EDE5;color:#AD8065;">
                ⌘
            </div>
            <div class="feature-title">Related Papers</div>
            <div class="feature-description">
                Explore connections between papers and
                discover related academic work.
            </div>
        </div>
        """)

        st.write("")

        st.button(
            "Explore connections →",
            key="home_related_papers",
            use_container_width=True,
            on_click=open_workspace,
            args=("Related Papers",)
        )


# =========================================================
# 7. SINGLE RESEARCH WORKSPACE
# =========================================================

elif st.session_state.nav_page == "Research Workspace":

    render_html("""
    <div class="workspace-header">

        <div class="workspace-eyebrow">
            INTELLIGENT RESEARCH DISCOVERY
        </div>

        <div class="workspace-title">
            Research Workspace
        </div>

        <div class="workspace-description">
            Search publications, retrieve paper information,
            and explore connections across academic research.
        </div>

    </div>
    """)

    # -----------------------------------------------------
    # 7.1 RESEARCH CAPABILITIES
    # -----------------------------------------------------

    with st.container(border=True):

        st.markdown("### What can I help you research?")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown("**🔍 Find Papers**")
            st.caption(
                "Search publications by topic or research question."
            )

        with col2:
            st.markdown("**📄 Paper Details**")
            st.caption(
                "Retrieve information about a specific paper."
            )

        with col3:
            st.markdown("**🔗 Related Papers**")
            st.caption(
                "Discover papers connected through authors, topics, and citations."
            )

    # -----------------------------------------------------
    # 7.2 CONVERSATION HISTORY
    # -----------------------------------------------------

    if st.session_state.agent_messages:

        st.markdown("### Research Conversation")

        for message in st.session_state.agent_messages:

            # User messages
            if isinstance(message, HumanMessage):

                with st.chat_message("user"):
                    st.markdown(message.content)

            # Assistant messages
            elif isinstance(message, AIMessage):

                # Display actual assistant response.
                if message.content:

                    with st.chat_message("assistant"):
                        st.markdown(message.content)

                # Display agent tool calls.
                if message.tool_calls:

                    with st.expander(
                        "🔧 Knowledge Graph execution",
                        expanded=False
                    ):

                        for tool_call in message.tool_calls:

                            st.markdown(
                                f"**Tool:** `{tool_call['name']}`"
                            )

                            st.markdown("Arguments:")
                            st.json(tool_call["args"])

            # Display tool execution results.
            elif isinstance(message, ToolMessage):

                with st.expander(
                    f"📊 Tool result: {message.name or 'Research tool'}",
                    expanded=False
                ):

                    st.write(message.content)

    # -----------------------------------------------------
    # 7.3 USER INPUT
    # -----------------------------------------------------

    st.divider()

    with st.form("research_query_form", clear_on_submit=True):

        user_input = st.text_area(
            "Your research question",
            placeholder=(
                "e.g. Find recent papers about GraphRAG, "
                "explain a particular paper, or find papers "
                "related to a given publication..."
            ),
            height=110
        )

        submitted = st.form_submit_button(
            "Ask Research Assistant",
            use_container_width=True
        )

        if submitted:

            if not user_input.strip():

                st.warning("Please enter a research question.")

            else:

                # Add the user's question to conversation history.
                st.session_state.agent_messages.append(
                    HumanMessage(content=user_input.strip())
                )

                try:

                    with st.spinner(
                        "Research assistant is exploring the knowledge graph..."
                    ):

                        # Invoke the LangGraph research agent.
                        response = research_agent.invoke({
                            "messages": st.session_state.agent_messages
                        })

                        # Preserve the complete conversation,
                        # including AI tool calls and tool results.
                        st.session_state.agent_messages = (
                            response["messages"]
                        )

                    # Refresh the page to display the new conversation.
                    st.rerun()

                except Exception as error:

                    # Remove the unanswered user message.
                    st.session_state.agent_messages.pop()

                    st.error(
                        f"Unable to process your query: {error}"
                    )

    # -----------------------------------------------------
    # 7.4 WORKSPACE INFORMATION
    # -----------------------------------------------------

    render_html("""
    <div class="workspace-note">
        ✦ &nbsp; Your research assistant uses a Knowledge Graph
        to retrieve structured information and ground its responses
        in relationships between academic publications.
    </div>
    """)

    # -----------------------------------------------------
    # 7.5 CLEAR CONVERSATION
    # -----------------------------------------------------

    if st.session_state.agent_messages:

        if st.button(
            "Clear conversation",
            key="clear_research_conversation",
            type="secondary"
        ):

            st.session_state.agent_messages = []
            st.rerun()

# =========================================================
# 8. FOOTER
# =========================================================

render_html("""
<div class="footer">
    RESEARCH ASSISTANT &nbsp; · &nbsp;
    POWERED BY CONNECTED KNOWLEDGE
</div>
""")
