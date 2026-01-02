import json
from datetime import datetime, timezone
from typing import List, Optional, Any, Dict

from chainlit.data.sql_alchemy import SQLAlchemyDataLayer
from chainlit.data.utils import queue_until_user_message
from chainlit.logger import logger

# Corrected Imports
from chainlit.types import ThreadDict, FeedbackDict
from chainlit.step import StepDict
from chainlit.element import ElementDict

# ----------------------------------------- chainlit 2.6.3 fix ----------------------------------------------
class CustomDataLayer(SQLAlchemyDataLayer):
    async def update_thread(
        self,
        thread_id: str,
        name: Optional[str] = None,
        user_id: Optional[str] = None,
        metadata: Optional[Dict] = None,
        tags: Optional[List[str]] = None,
    ):
        """
        Modified *update_thread* to fix metadata-overwrite problem. 
        """
        
        if self.show_logger:
            logger.info(f"SQLAlchemy: update_thread, thread_id={thread_id}")

        user_identifier = None
        if user_id:
            user_identifier = await self._get_user_identifer_by_id(user_id)

        if metadata is not None:
            existing = await self.execute_sql(
                query='SELECT "metadata" FROM threads WHERE "id" = :id',
                parameters={"id": thread_id},
            )
            
            base = {}
            
            if isinstance(existing, list) and existing:
                raw = existing[0].get("metadata") or {}
                
                if isinstance(raw, str):
                    try:
                        base = json.loads(raw)
                    except json.JSONDecodeError:
                        base = {}
                        
                elif isinstance(raw, dict):
                    base = raw
                    
            incoming = {k: v for k, v in metadata.items() if v is not None}
            metadata = {**base, **incoming}

        name_value = name
        if name_value is None and metadata:
            name_value = metadata.get("name")
        created_at_value = (
            await self.get_current_timestamp() if metadata is None else None
        )

        data = {
            "id": thread_id,
            "createdAt": created_at_value,
            "name": name_value,
            "userId": user_id,
            "userIdentifier": user_identifier,
            "tags": tags,
            "metadata": json.dumps(metadata) if metadata else None,
        }
        
        parameters = {
            key: value for key, value in data.items() if value is not None
        }  # Remove keys with None values
        
        columns = ", ".join(f'"{key}"' for key in parameters.keys())
        values = ", ".join(f":{key}" for key in parameters.keys())
        updates = ", ".join(
            f'"{key}" = EXCLUDED."{key}"' for key in parameters.keys() if key != "id"
        )
        
        query = f"""
            INSERT INTO threads ({columns})
            VALUES ({values})
            ON CONFLICT ("id") DO UPDATE
            SET {updates};
        """
        
        await self.execute_sql(query=query, parameters=parameters)

#------------------------------------------ chainlit 2.9.3 -> fix ------------------------------------------
class CustomSQLAlchemyDataLayer(SQLAlchemyDataLayer):
    """
    Using in *chainlit 2.9.3* -> (...).
    
    Overrides the default SQLAlchemyDataLayer to fix:
    
    0. Saving metadata without overdrive all the old data (already-fixed in 2.9.3 | No need to fix) -> **Problem solved**.
    1. Timestamp precision/timezone issues (Read & Write).
    2. JSON parsing for SQLite.
    3. Prevents 'Empty Message' overwrite by standardizing DB inputs.
    """

    def _iso_format(self, dt):
        """Helper to ensure all datetimes are strict ISO 8601 strings with timezone."""
        if not dt:
            return None

        # Handle strings (fix missing T/Z if needed)
        if isinstance(dt, str):
            if " " in dt and "T" not in dt:
                dt = dt.replace(" ", "T")
            if "Z" not in dt and "+" not in dt:
                dt += "Z"
            return dt

        # Handle datetime objects
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()

    def _safe_json_load(self, value: Any) -> dict:
        """Safely parse JSON strings from DB."""
        if isinstance(value, str):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return {}
        return value if isinstance(value, dict) else {}

    async def get_current_timestamp(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    # ================= WRITING DATA (FIXED) =================

    @queue_until_user_message()
    async def create_step(self, step_dict: StepDict):
        """
        Override create_step to force ISO timestamps and Safe JSON before saving.
        This prevents the 'Ghost Step' issue where updates fail to find the row.
        """
        # 1. Ensure Thread Exists (Standard Chainlit behavior)
        await self.update_thread(step_dict["threadId"])

        if self.show_logger:
            logger.info(f"CustomSQLAlchemy: create_step, step_id={step_dict.get('id')}")

        # 2. FIX: Format Timestamps for DB (Ensure consistency)
        if "createdAt" in step_dict:
            step_dict["createdAt"] = self._iso_format(step_dict.get("createdAt"))
        if "start" in step_dict:
            step_dict["start"] = self._iso_format(step_dict.get("start"))
        if "end" in step_dict:
            step_dict["end"] = self._iso_format(step_dict.get("end"))

        # 3. Handle Boolean/None conversions
        step_dict["showInput"] = (
            str(step_dict.get("showInput", "")).lower()
            if "showInput" in step_dict
            else None
        )

        # 4. Prepare parameters
        parameters = {
            key: value
            for key, value in step_dict.items()
            if value is not None and not (isinstance(value, dict) and not value)
        }

        if step_dict.get("type") == "assistant_message" and step_dict.get("output") == "":
            # Log warning if we are about to save empty assistant message
            if self.show_logger:
                logger.warning(f"Attempting to save EMPTY output for step {step_dict.get('id')}")

        # 5. FIX: Ensure Metadata/Generation are strings (for SQLite/Text columns)
        parameters["metadata"] = json.dumps(step_dict.get("metadata", {}))
        parameters["generation"] = json.dumps(step_dict.get("generation", {}))

        # 6. Execute Upsert
        columns = ", ".join(f'"{key}"' for key in parameters.keys())
        values = ", ".join(f":{key}" for key in parameters.keys())
        updates = ", ".join(
            f'"{key}" = :{key}' for key in parameters.keys() if key != "id"
        )
        query = f"""
            INSERT INTO steps ({columns})
            VALUES ({values})
            ON CONFLICT (id) DO UPDATE
            SET {updates};
        """
        await self.execute_sql(query=query, parameters=parameters)

    @queue_until_user_message()
    async def update_step(self, step_dict: StepDict):
        # Just wrapper for create_step (upsert)
        if self.show_logger:
            logger.info(f"CustomSQLAlchemy: update_step, step_id={step_dict.get('id')}")
        await self.create_step(step_dict)

    # ================= READING DATA (PREVIOUS FIX) =================

    async def get_all_user_threads(
            self, user_id: Optional[str] = None, thread_id: Optional[str] = None
    ) -> Optional[List[ThreadDict]]:
        if self.show_logger:
            logger.info("CustomSQLAlchemy: get_all_user_threads")

        user_threads_query = """
            SELECT
                t."id" AS thread_id,
                t."createdAt" AS thread_createdat,
                t."name" AS thread_name,
                t."userId" AS user_id,
                t."userIdentifier" AS user_identifier,
                t."tags" AS thread_tags,
                t."metadata" AS thread_metadata,
                MAX(s."createdAt") AS updatedAt
            FROM threads t
            LEFT JOIN steps s ON t."id" = s."threadId"
            WHERE t."userId" = :user_id OR t."id" = :thread_id
            GROUP BY
                t."id",
                t."createdAt",
                t."name",
                t."userId",
                t."userIdentifier",
                t."tags",
                t."metadata"
            ORDER BY updatedAt DESC NULLS LAST
            LIMIT :limit
        """
        user_threads = await self.execute_sql(
            query=user_threads_query,
            parameters={
                "user_id": user_id,
                "limit": self.user_thread_limit,
                "thread_id": thread_id,
            },
        )
        if not isinstance(user_threads, list):
            return None
        if not user_threads:
            return []
        else:
            thread_ids = (
                    "('"
                    + "','".join(map(str, [thread["thread_id"] for thread in user_threads]))
                    + "')"
            )

        steps_feedbacks_query = f"""
            SELECT
                s."id" AS step_id,
                s."name" AS step_name,
                s."type" AS step_type,
                s."threadId" AS step_threadid,
                s."parentId" AS step_parentid,
                s."streaming" AS step_streaming,
                s."waitForAnswer" AS step_waitforanswer,
                s."isError" AS step_iserror,
                s."metadata" AS step_metadata,
                s."tags" AS step_tags,
                s."input" AS step_input,
                s."output" AS step_output,
                s."createdAt" AS step_createdat,
                s."start" AS step_start,
                s."end" AS step_end,
                s."generation" AS step_generation,
                s."showInput" AS step_showinput,
                s."language" AS step_language,
                f."value" AS feedback_value,
                f."comment" AS feedback_comment,
                f."id" AS feedback_id
            FROM steps s LEFT JOIN feedbacks f ON s."id" = f."forId"
            WHERE s."threadId" IN {thread_ids}
            ORDER BY s."createdAt" ASC
        """
        steps_feedbacks = await self.execute_sql(
            query=steps_feedbacks_query, parameters={}
        )

        elements_query = f"""
            SELECT
                e."id" AS element_id,
                e."threadId" as element_threadid,
                e."type" AS element_type,
                e."chainlitKey" AS element_chainlitkey,
                e."url" AS element_url,
                e."objectKey" as element_objectkey,
                e."name" AS element_name,
                e."display" AS element_display,
                e."size" AS element_size,
                e."language" AS element_language,
                e."page" AS element_page,
                e."forId" AS element_forid,
                e."mime" AS element_mime,
                e."props" AS props
            FROM elements e
            WHERE e."threadId" IN {thread_ids}
        """
        elements = await self.execute_sql(query=elements_query, parameters={})

        thread_dicts = {}
        for thread in user_threads:
            thread_id = thread["thread_id"]
            if thread_id is not None:
                thread_dicts[thread_id] = ThreadDict(
                    id=thread_id,
                    createdAt=self._iso_format(thread["thread_createdat"]),
                    name=thread["thread_name"],
                    userId=thread["user_id"],
                    userIdentifier=thread["user_identifier"],
                    tags=thread["thread_tags"],
                    metadata=self._safe_json_load(thread["thread_metadata"]),
                    steps=[],
                    elements=[],
                )

        if isinstance(steps_feedbacks, list):
            for step_feedback in steps_feedbacks:
                thread_id = step_feedback["step_threadid"]
                if thread_id is not None:
                    feedback = None
                    if step_feedback["feedback_value"] is not None:
                        feedback = FeedbackDict(
                            forId=step_feedback["step_id"],
                            id=step_feedback.get("feedback_id"),
                            value=step_feedback["feedback_value"],
                            comment=step_feedback.get("feedback_comment"),
                        )

                    step_dict = StepDict(
                        id=step_feedback["step_id"],
                        name=step_feedback["step_name"],
                        type=step_feedback["step_type"],
                        threadId=thread_id,
                        parentId=step_feedback.get("step_parentid"),
                        streaming=step_feedback.get("step_streaming", False),
                        waitForAnswer=step_feedback.get("step_waitforanswer"),
                        isError=step_feedback.get("step_iserror"),
                        metadata=self._safe_json_load(step_feedback.get("step_metadata")),
                        tags=step_feedback.get("step_tags"),
                        input=(
                            step_feedback.get("step_input", "")
                            if step_feedback.get("step_showinput")
                               not in [None, "false"]
                            else ""
                        ),
                        output=step_feedback.get("step_output", ""),
                        createdAt=self._iso_format(step_feedback.get("step_createdat")),
                        start=self._iso_format(step_feedback.get("step_start")),
                        end=self._iso_format(step_feedback.get("step_end")),
                        generation=self._safe_json_load(step_feedback.get("step_generation")),
                        showInput=step_feedback.get("step_showinput"),
                        language=step_feedback.get("step_language"),
                        feedback=feedback,
                    )
                    thread_dicts[thread_id]["steps"].append(step_dict)

        if isinstance(elements, list):
            for element in elements:
                thread_id = element["element_threadid"]
                if thread_id is not None:
                    element_url: str | None = None
                    object_key_val = element.get("element_objectkey")
                    if (
                            self.storage_provider is not None
                            and isinstance(object_key_val, str)
                            and object_key_val.strip()
                    ):
                        try:
                            element_url = await self.storage_provider.get_read_url(
                                object_key=object_key_val,
                            )
                        except Exception as e:
                            logger.warning(
                                f"Failed to get read URL: {e}. Falling back."
                            )
                            element_url = element.get("element_url")
                    else:
                        element_url = element.get("element_url")

                    element_dict = ElementDict(
                        id=element["element_id"],
                        threadId=thread_id,
                        type=element["element_type"],
                        chainlitKey=element.get("element_chainlitkey"),
                        url=element_url,
                        objectKey=element.get("element_objectkey"),
                        name=element["element_name"],
                        display=element["element_display"],
                        size=element.get("element_size"),
                        language=element.get("element_language"),
                        autoPlay=element.get("element_autoPlay"),
                        playerConfig=element.get("element_playerconfig"),
                        page=element.get("element_page"),
                        props=self._safe_json_load(element.get("props")),
                        forId=element.get("element_forid"),
                        mime=element.get("element_mime"),
                    )
                    thread_dicts[thread_id]["elements"].append(element_dict)

        return list(thread_dicts.values())