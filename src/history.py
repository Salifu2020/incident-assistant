"""
Search history and saved queries management.
"""
import os
import json
from datetime import datetime
from typing import List, Dict, Optional
import threading

# Get project root directory
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY_FILE = os.path.join(PROJECT_ROOT, "data", "search_history.json")
SAVED_QUERIES_FILE = os.path.join(PROJECT_ROOT, "data", "saved_queries.json")
FEEDBACK_FILE = os.path.join(PROJECT_ROOT, "data", "feedback.json")
CONVERSATIONS_FILE = os.path.join(PROJECT_ROOT, "data", "conversations.json")

# Thread lock for file operations
_file_lock = threading.Lock()


def ensure_data_dir():
    """Ensure the data directory exists."""
    data_dir = os.path.join(PROJECT_ROOT, "data")
    os.makedirs(data_dir, exist_ok=True)


def load_json_file(file_path: str, default: List) -> List:
    """Load JSON file, returning default if file doesn't exist."""
    ensure_data_dir()
    if not os.path.exists(file_path):
        return default.copy()
    
    try:
        with _file_lock:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if isinstance(data, list) else default.copy()
    except (json.JSONDecodeError, IOError) as e:
        print(f"⚠️ Error loading {file_path}: {e}")
        return default.copy()


def save_json_file(file_path: str, data: List):
    """Save data to JSON file."""
    ensure_data_dir()
    try:
        with _file_lock:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
    except IOError as e:
        print(f"❌ Error saving {file_path}: {e}")
        raise


class SearchHistory:
    """Manage search history."""
    
    MAX_HISTORY_ITEMS = 100  # Keep last 100 queries
    
    @staticmethod
    def add_query(query: str, response_length: int = 0, sources_count: int = 0, user_id: Optional[str] = None):
        """Add a query to search history."""
        history = load_json_file(HISTORY_FILE, [])
        
        # Add new entry
        entry = {
            "query": query,
            "timestamp": datetime.now().isoformat(),
            "response_length": response_length,
            "sources_count": sources_count,
            "user_id": user_id,
        }
        history.insert(0, entry)  # Add to beginning
        
        # Cap each user's history so one account cannot push another account out.
        if user_id is None:
            history = history[:SearchHistory.MAX_HISTORY_ITEMS]
        else:
            kept = []
            own = 0
            for item in history:
                if item.get("user_id") == user_id:
                    if own >= SearchHistory.MAX_HISTORY_ITEMS:
                        continue
                    own += 1
                kept.append(item)
            history = kept
        
        save_json_file(HISTORY_FILE, history)
    
    @staticmethod
    def get_history(limit: Optional[int] = None, user_id: Optional[str] = None) -> List[Dict]:
        """Get search history, optionally limited and scoped to one user."""
        history = load_json_file(HISTORY_FILE, [])
        if user_id is not None:
            history = [h for h in history if h.get("user_id") == user_id]
        if limit:
            return history[:limit]
        return history
    
    @staticmethod
    def clear_history(user_id: Optional[str] = None):
        """Clear search history. When user_id is set, only that user's rows are removed."""
        if user_id is None:
            save_json_file(HISTORY_FILE, [])
            return
        history = [h for h in load_json_file(HISTORY_FILE, []) if h.get("user_id") != user_id]
        save_json_file(HISTORY_FILE, history)
    
    @staticmethod
    def delete_history_item(timestamp: str, user_id: Optional[str] = None):
        """Delete a specific history item by timestamp."""
        history = load_json_file(HISTORY_FILE, [])
        kept = []
        for item in history:
            same_time = item.get("timestamp") == timestamp
            same_user = user_id is None or item.get("user_id") == user_id
            if same_time and same_user:
                continue
            kept.append(item)
        save_json_file(HISTORY_FILE, kept)


class SavedQueries:
    """Manage saved queries."""
    
    @staticmethod
    def save_query(query: str, name: Optional[str] = None, description: Optional[str] = None, user_id: Optional[str] = None):
        """Save a query."""
        saved = load_json_file(SAVED_QUERIES_FILE, [])
        
        # Check if query already exists for this user
        for item in saved:
            if item.get("query") == query and (user_id is None or item.get("user_id") == user_id):
                # Update existing
                if name:
                    item["name"] = name
                if description:
                    item["description"] = description
                item["updated_at"] = datetime.now().isoformat()
                save_json_file(SAVED_QUERIES_FILE, saved)
                return item
        
        # Create new saved query
        entry = {
            "query": query,
            "name": name or query[:50],  # Use query as name if not provided
            "description": description or "",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "usage_count": 0,
            "user_id": user_id,
        }
        saved.append(entry)
        save_json_file(SAVED_QUERIES_FILE, saved)
        return entry
    
    @staticmethod
    def get_all(user_id: Optional[str] = None) -> List[Dict]:
        """Get saved queries, optionally scoped to one user."""
        saved = load_json_file(SAVED_QUERIES_FILE, [])
        if user_id is None:
            return saved
        return [item for item in saved if item.get("user_id") == user_id]
    
    @staticmethod
    def get_by_query(query: str) -> Optional[Dict]:
        """Get a saved query by query text."""
        saved = SavedQueries.get_all()
        for item in saved:
            if item.get("query") == query:
                return item
        return None
    
    @staticmethod
    def increment_usage(query: str, user_id: Optional[str] = None):
        """Increment usage count for a saved query."""
        saved = load_json_file(SAVED_QUERIES_FILE, [])
        for item in saved:
            if item.get("query") == query and (user_id is None or item.get("user_id") == user_id):
                item["usage_count"] = item.get("usage_count", 0) + 1
                item["updated_at"] = datetime.now().isoformat()
                save_json_file(SAVED_QUERIES_FILE, saved)
                break
    
    @staticmethod
    def delete_saved_query(query: str, user_id: Optional[str] = None):
        """Delete a saved query."""
        saved = load_json_file(SAVED_QUERIES_FILE, [])
        saved = [
            s for s in saved
            if not (s.get("query") == query and (user_id is None or s.get("user_id") == user_id))
        ]
        save_json_file(SAVED_QUERIES_FILE, saved)
    
    @staticmethod
    def update_saved_query(query: str, name: Optional[str] = None, description: Optional[str] = None, user_id: Optional[str] = None):
        """Update a saved query."""
        saved = load_json_file(SAVED_QUERIES_FILE, [])
        for item in saved:
            if item.get("query") == query and (user_id is None or item.get("user_id") == user_id):
                if name is not None:
                    item["name"] = name
                if description is not None:
                    item["description"] = description
                item["updated_at"] = datetime.now().isoformat()
                save_json_file(SAVED_QUERIES_FILE, saved)
                return item
        return None




class ConversationManager:
    """Manage conversation threads and context."""
    
    @staticmethod
    def create_conversation(title: Optional[str] = None, user_id: Optional[str] = None) -> Dict:
        """Create a new conversation."""
        conversations = load_json_file(CONVERSATIONS_FILE, [])
        
        conversation_id = datetime.now().isoformat().replace(":", "-").replace(".", "-")
        conversation = {
            "id": conversation_id,
            "user_id": user_id,
            "title": title or f"Conversation {len(conversations) + 1}",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "messages": [],
            "context_enabled": True,
            "message_count": 0
        }
        
        conversations.append(conversation)
        save_json_file(CONVERSATIONS_FILE, conversations)
        return conversation
    
    @staticmethod
    def get_conversation(conversation_id: str) -> Optional[Dict]:
        """Get a conversation by ID."""
        conversations = load_json_file(CONVERSATIONS_FILE, [])
        for conv in conversations:
            if conv.get("id") == conversation_id:
                return conv
        return None
    
    @staticmethod
    def get_all_conversations(user_id: Optional[str] = None) -> List[Dict]:
        """Get conversations, sorted by most recent. When user_id is set, only that user's threads."""
        conversations = load_json_file(CONVERSATIONS_FILE, [])
        if user_id is not None:
            conversations = [c for c in conversations if c.get("user_id") == user_id]
        return sorted(conversations, key=lambda x: x.get("updated_at", ""), reverse=True)
    
    @staticmethod
    def list_conversations() -> List[Dict]:
        """Alias for get_all_conversations for backward compatibility."""
        return ConversationManager.get_all_conversations()
    
    @staticmethod
    def add_message(
        conversation_id: str,
        role: str,
        content: str,
        sources: List[Dict] = None,
        confidence: Optional[Dict] = None,
        verification: Optional[Dict] = None,
    ):
        """Add a message to a conversation."""
        conversations = load_json_file(CONVERSATIONS_FILE, [])
        
        for conv in conversations:
            if conv.get("id") == conversation_id:
                message = {
                    "role": role,
                    "content": content,
                    "sources": sources or [],
                    "timestamp": datetime.now().isoformat(),
                }
                if confidence:
                    message["confidence"] = confidence
                if verification:
                    message["verification"] = verification
                conv["messages"].append(message)
                conv["message_count"] = len(conv["messages"])
                conv["updated_at"] = datetime.now().isoformat()
                
                # Name the thread from the first question. Default titles look like "Conversation 12".
                title = (conv.get("title") or "").strip()
                if role == "user" and (not title or title.startswith("Conversation ")):
                    user_turns = [m for m in conv["messages"] if m.get("role") == "user"]
                    if len(user_turns) == 1:
                        conv["title"] = content[:50] + ("..." if len(content) > 50 else "")
                
                save_json_file(CONVERSATIONS_FILE, conversations)
                return message
        
        return None

    @staticmethod
    def add_exchange(
        conversation_id: str,
        user_text: str,
        assistant_text: str,
        sources: List[Dict] = None,
        confidence: Optional[Dict] = None,
        verification: Optional[Dict] = None,
    ):
        """Save one question and its answer, including sources and confidence."""
        if not conversation_id or not (user_text or "").strip():
            return None
        ConversationManager.add_message(conversation_id, "user", user_text.strip())
        return ConversationManager.add_message(
            conversation_id,
            "assistant",
            (assistant_text or "").strip(),
            sources or [],
            confidence=confidence,
            verification=verification,
        )
    
    @staticmethod
    def get_conversation_context(conversation_id: str, max_messages: int = 5) -> List[Dict]:
        """Get recent messages from a conversation for context."""
        conversation = ConversationManager.get_conversation(conversation_id)
        if not conversation:
            return []
        
        messages = conversation.get("messages", [])
        # Get last max_messages exchanges (user + assistant pairs)
        recent = messages[-max_messages * 2:] if len(messages) > max_messages * 2 else messages
        
        # Format for LLM context
        context = []
        for msg in recent:
            context.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", "")
            })
        
        return context
    
    @staticmethod
    def update_conversation(conversation_id: str, title: Optional[str] = None, context_enabled: Optional[bool] = None):
        """Update conversation metadata."""
        conversations = load_json_file(CONVERSATIONS_FILE, [])
        
        for conv in conversations:
            if conv.get("id") == conversation_id:
                if title is not None:
                    conv["title"] = title
                if context_enabled is not None:
                    conv["context_enabled"] = context_enabled
                conv["updated_at"] = datetime.now().isoformat()
                save_json_file(CONVERSATIONS_FILE, conversations)
                return conv
        
        return None
    
    @staticmethod
    def delete_conversation(conversation_id: str):
        """Delete a conversation."""
        conversations = load_json_file(CONVERSATIONS_FILE, [])
        conversations = [c for c in conversations if c.get("id") != conversation_id]
        save_json_file(CONVERSATIONS_FILE, conversations)
    
    @staticmethod
    def clear_conversation(conversation_id: str):
        """Clear all messages from a conversation."""
        conversations = load_json_file(CONVERSATIONS_FILE, [])
        
        for conv in conversations:
            if conv.get("id") == conversation_id:
                conv["messages"] = []
                conv["message_count"] = 0
                conv["updated_at"] = datetime.now().isoformat()
                save_json_file(CONVERSATIONS_FILE, conversations)
                return conv
        
        return None


class AnswerFeedback:
    """Manage answer quality feedback."""
    
    @staticmethod
    def add_feedback(
        query: str,
        response: str,
        rating: int,  # 1-5 stars or -1 (thumbs down), 1 (thumbs up)
        feedback_type: str = "rating",  # "rating", "thumbs", "detailed"
        comment: Optional[str] = None,
        sources_count: int = 0,
        user_id: Optional[str] = None,
    ):
        """Add feedback for an answer."""
        feedback = load_json_file(FEEDBACK_FILE, [])
        
        entry = {
            "query": query,
            "response_preview": response[:200] if response else "",  # Store preview
            "rating": rating,
            "feedback_type": feedback_type,
            "comment": comment or "",
            "sources_count": sources_count,
            "timestamp": datetime.now().isoformat(),
            "user_id": user_id,
        }
        
        feedback.append(entry)
        save_json_file(FEEDBACK_FILE, feedback)
        return entry
    
    @staticmethod
    def get_feedback(limit: Optional[int] = None, user_id: Optional[str] = None) -> List[Dict]:
        """Get feedback entries, optionally scoped to one user."""
        feedback = load_json_file(FEEDBACK_FILE, [])
        if user_id is not None:
            feedback = [f for f in feedback if f.get("user_id") == user_id]
        if limit:
            return feedback[:limit]
        return feedback
    
    @staticmethod
    def get_feedback_stats(user_id: Optional[str] = None, rows: Optional[List[Dict]] = None) -> Dict:
        """Get feedback statistics."""
        feedback = rows if rows is not None else AnswerFeedback.get_feedback(user_id=user_id)
        
        if not feedback:
            return {
                "total": 0,
                "average_rating": 0.0,
                "thumbs_up": 0,
                "thumbs_down": 0,
                "ratings_distribution": {}
            }
        
        ratings = [f.get("rating", 0) for f in feedback if f.get("feedback_type") == "rating" and f.get("rating", 0) > 0]
        thumbs_up = len([f for f in feedback if f.get("rating") == 1 and f.get("feedback_type") == "thumbs"])
        thumbs_down = len([f for f in feedback if f.get("rating") == -1 and f.get("feedback_type") == "thumbs"])
        
        # Rating distribution
        distribution = {}
        for rating in ratings:
            distribution[rating] = distribution.get(rating, 0) + 1
        
        average_rating = sum(ratings) / len(ratings) if ratings else 0.0
        
        return {
            "total": len(feedback),
            "average_rating": round(average_rating, 2),
            "thumbs_up": thumbs_up,
            "thumbs_down": thumbs_down,
            "ratings_distribution": distribution,
            "positive_feedback": thumbs_up + len([r for r in ratings if r >= 4]),
            "negative_feedback": thumbs_down + len([r for r in ratings if r <= 2])
        }
    
    @staticmethod
    def get_feedback_by_query(query: str) -> Optional[Dict]:
        """Get feedback for a specific query."""
        feedback = AnswerFeedback.get_feedback()
        # Find most recent feedback for this query
        for entry in reversed(feedback):
            if entry.get("query") == query:
                return entry
        return None

