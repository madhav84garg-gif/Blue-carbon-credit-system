# app.py
import streamlit as st
import hashlib
import time
import pandas as pd
import uuid

st.set_page_config(page_title="Blue Carbon Registry & Marketplace", layout="wide")

# ---------------- BLOCKCHAIN & TOKEN SIMULATION ----------------
class Block:
    def __init__(self, index, timestamp, data, previous_hash):
        self.index = index
        self.timestamp = timestamp
        self.data = data   # dict or string describing action
        self.previous_hash = previous_hash
        self.hash = self.calculate_hash()

    def calculate_hash(self):
        # make deterministic string from data
        data_string = str(self.data)
        block_string = f"{self.index}{self.timestamp}{data_string}{self.previous_hash}"
        return hashlib.sha256(block_string.encode()).hexdigest()

class Blockchain:
    def __init__(self):
        self.chain = [self.create_genesis_block()]

    def create_genesis_block(self):
        return Block(0, time.time(), {"type":"genesis","note":"Blue Carbon Registry Genesis"}, "0")

    def get_latest_block(self):
        return self.chain[-1]

    def add_block(self, data):
        latest_block = self.get_latest_block()
        new_block = Block(len(self.chain), time.time(), data, latest_block.hash)
        self.chain.append(new_block)

    def is_chain_valid(self):
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i-1]
            if current.hash != current.calculate_hash():
                return False
            if current.previous_hash != previous.hash:
                return False
        return True

# ---------------- APP STATE ----------------
if "bc" not in st.session_state:
    st.session_state.bc = Blockchain()
    # balances: Govt holds minted credits until sold
    st.session_state.govt_balance = 0
    st.session_state.industries = {"Industry A": 0, "Industry B": 0, "Industry C": 0}
    # tokens: list of token dicts {token_id, project, amount, owner}
    st.session_state.tokens = []
    # projects: list of dicts with MRV hash, name, credits, verified flag
    st.session_state.projects = []

bc = st.session_state.bc

# ---------- UI HEADER ----------
st.title("🌊 Blue Carbon Registry & Marketplace — Prototype")
st.markdown(
    """
    **Solution:** A blockchain-backed registry where Government registers verified *Blue Carbon* projects, 
    uploads MRV (Monitoring-Reporting-Verification) evidence, receives tokenized carbon credits, and sells them to Industry via a transparent marketplace.
    """
)

# ---------- Layout: Left (Govt actions) / Right (Marketplace & Dashboard) ----------
left, right = st.columns([1.1, 1])

with left:
    st.header("🏛 Government — Register Project & Tokenize Credits")

    with st.form("project_form"):
        pname = st.text_input("Project Name (e.g., Mangrove Restoration)")
        pdesc = st.text_area("Short Description (optional)")
        credits = st.number_input("Credits to Issue (integer)", min_value=1, step=1, value=100)
        mrv_file = st.file_uploader("Upload MRV file (pdf/csv/txt) — will be hashed for provenance", type=["pdf","csv","txt"])
        approve = st.form_submit_button("🆕 Register & Tokenize Project")
        if approve:
            if not pname:
                st.error("Please enter a project name.")
            else:
                # compute MRV hash (if file provided) or simulated MRV hash
                if mrv_file is not None:
                    raw = mrv_file.read()
                    mrv_hash = hashlib.sha256(raw).hexdigest()
                else:
                    # simulate MRV hash from name+desc+time for demo
                    mrv_hash = hashlib.sha256(f"{pname}{pdesc}{time.time()}".encode()).hexdigest()

                # save project entry
                project = {
                    "project_id": str(uuid.uuid4())[:8],
                    "name": pname,
                    "description": pdesc,
                    "credits_issued": int(credits),
                    "mrv_hash": mrv_hash,
                    "verified": True,   # in prototype we treat as verified on registration
                    "timestamp": time.ctime()
                }
                st.session_state.projects.append(project)

                # Tokenize: create tokens equal to credits (for demo tokens are 1-credit each with unique token_id)
                new_tokens = []
                for _ in range(int(credits)):
                    token = {
                        "token_id": str(uuid.uuid4())[:12],
                        "project": pname,
                        "owner": "GOVT",  # starts with government
                        "issued_at": time.ctime(),
                    }
                    new_tokens.append(token)
                    st.session_state.tokens.append(token)

                # increase govt balance and add a blockchain entry
                st.session_state.govt_balance += int(credits)
                data = {"type":"issue_project", "project": pname, "credits": int(credits), "mrv_hash": mrv_hash}
                bc.add_block(data)

                st.success(f"Project '{pname}' registered and {credits} credits tokenized. MRV hash: `{mrv_hash[:16]}...`")
                st.info("Tokens created and held by GOVT until sold in marketplace.")

    st.markdown("---")
    st.subheader("🔎 Registered Projects")
    if st.session_state.projects:
        for proj in st.session_state.projects[::-1]:
            st.markdown(f"**{proj['name']}** ({proj['credits_issued']} credits) — MRV `{proj['mrv_hash'][:16]}...` — Verified: {proj['verified']}")
            with st.expander("Details"):
                st.write(proj)
    else:
        st.write("No projects registered yet. Add a project to tokenize credits.")

with right:
    st.header("🏢 Marketplace — Buy / Transfer Tokens")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Buy Credits (Industry)")
        industry = st.selectbox("Select Industry", list(st.session_state.industries.keys()))
        buy_amount = st.number_input("Credits to Buy", min_value=1, step=1, value=10, key="buy_amount")
        if st.button("💸 Purchase from Govt"):
            if buy_amount <= st.session_state.govt_balance:
                # transfer that many tokens from GOVT to industry
                transferred = 0
                for token in st.session_state.tokens:
                    if token["owner"] == "GOVT" and transferred < buy_amount:
                        token["owner"] = industry
                        transferred += 1
                st.session_state.govt_balance -= transferred
                st.session_state.industries[industry] += transferred
                # add blockchain transaction
                tx = {"type":"transfer", "from":"GOVT", "to":industry, "amount": transferred}
                bc.add_block(tx)
                st.success(f"{transferred} credits transferred to {industry}")
            else:
                st.error("Not enough govt credits to sell. Register more projects first.")

    with col2:
        st.subheader("Secondary — Transfer (Industry → Industry)")
        from_ind = st.selectbox("From (owner)", list(st.session_state.industries.keys()), index=0, key="from_ind")
        to_ind = st.selectbox("To (recipient)", list(st.session_state.industries.keys()), index=1, key="to_ind")
        transfer_amt = st.number_input("Credits to Transfer", min_value=1, step=1, key="transfer_amt")
        if st.button("🔁 Transfer Between Industries"):
            if from_ind == to_ind:
                st.error("Choose different sender and receiver.")
            elif transfer_amt <= st.session_state.industries[from_ind]:
                # move tokens
                moved = 0
                for token in st.session_state.tokens:
                    if token["owner"] == from_ind and moved < transfer_amt:
                        token["owner"] = to_ind
                        moved += 1
                st.session_state.industries[from_ind] -= moved
                st.session_state.industries[to_ind] += moved
                tx = {"type":"transfer", "from":from_ind, "to":to_ind, "amount": moved}
                bc.add_block(tx)
                st.success(f"{moved} credits moved from {from_ind} to {to_ind}")
            else:
                st.error(f"{from_ind} does not have enough credits.")

    st.markdown("---")
    st.subheader("📦 Token Inventory (sample view)")
    if st.session_state.tokens:
        df_tokens = pd.DataFrame(st.session_state.tokens)
        # show a sample first 20 tokens for clarity
        st.dataframe(df_tokens.head(50))
    else:
        st.write("No tokens minted yet.")

# ---------- Dashboard: Balances & Chart ----------
st.markdown("---")
st.header("📊 Balances & Verification Dashboard")
colA, colB = st.columns([1,2])
with colA:
    st.metric("Government Balance (credits)", st.session_state.govt_balance)
    for ind, bal in st.session_state.industries.items():
        st.metric(f"{ind}", bal)

with colB:
    # bar chart
    chart_df = pd.DataFrame({
        "entity": ["GOVT"] + list(st.session_state.industries.keys()),
        "credits": [st.session_state.govt_balance] + list(st.session_state.industries.values())
    })
    st.bar_chart(data=chart_df.set_index("entity"))

# ---------- Blockchain Ledger ----------
st.markdown("---")
st.header("🔗 Blockchain Ledger")
st.write("Each block shows actions (project issuance, transfers) and immutable hashes for provenance.")
for block in bc.chain:
    with st.expander(f"Block {block.index} — {block.data.get('type') if isinstance(block.data, dict) else block.data}"):
        st.write("**Timestamp:**", time.ctime(block.timestamp))
        st.write("**Data:**", block.data)
        st.write("**Hash:**", block.hash)
        st.write("**Previous Hash:**", block.previous_hash)

st.markdown("---")
st.header("✅ Integrity Check")
if bc.is_chain_valid():
    st.success("Blockchain integrity OK ✅ — ledger is consistent")
else:
    st.error("Blockchain integrity FAILED ❌ — ledger tampered")

# ---------- Small Help / Demo Script ----------
st.markdown("---")
st.header("🚀 Demo Script (what to show judges)")
st.markdown("""
1. Click **Register & Tokenize Project** — add *Mangrove Restoration* with 100 credits and upload example MRV file (or leave blank).
2. Show the MRV hash stored in project entry → explain this is proof of submitted MRV and its hash is immutably recorded on the blockchain.
3. Go to **Marketplace** and make **Industry A** buy 40 credits. Show tokens transferred and blockchain block for the transfer.
4. Show **Balances** and the **bar chart**.
5. Expand a ledger block and show hashes to prove immutability.
6. Explain future work: replace simulation with real smart contracts (Solidity), integrate third-party verifiers for MRV, and build trading/exchange features.
""")
