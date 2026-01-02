import base64
import chainlit as cl
from processor.rcm_question import generate_rcm_questions
from agent_builder import getOrCreate_agent, save_memory_to_thread, getOrCreate_memory
from utils.formater import reference_formater, inject_images_into_answer, fix_markdown_spacing, limit_markdown_tables

# from agent_builder import getOrCreate_agent

@cl.step(name = "Đang tạo câu trả lời", type = "process")
async def generate_llm_answer(transcription : str, attachment : list = []):
    """
    Base thinking-level of workflow:
    - ensure agent (policy-aware, thread-aware)
    - invoke LLM
    - prune + persist
    """
    
    thread_id = cl.context.session.thread_id
    if not thread_id:
        raise RuntimeError("No thread_id in session")
    
    
    agent = await getOrCreate_agent()
    
    multimodal_input = [
        {
            "type": "text",
            "text": transcription
        }
    ]
    
    for file in attachment or []:
        mime = getattr(file, "mime", "") or ""
        if mime.startswith("image/") and getattr(file, "path", None):
            with open(file.path, "rb") as img_file:
                encoded = base64.b64encode(img_file.read()).decode("utf-8")
            # keep mime type if you have it
            multimodal_input.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{encoded}"},
                }
            )
            
    result = await agent.ainvoke({"input": multimodal_input})
    
    # create (1st time) | get (2rd ->) Memory
    memory = await getOrCreate_memory(thread_id)
    await memory.aprune()
    
    intermediate_steps = result["intermediate_steps"]
    context = []
    for tool_used in intermediate_steps:
        if 'retrieve' in tool_used[0].tool:
            context = tool_used[1]
            
    output = result.get("output", "")
    if not isinstance(output, str):
        if hasattr(output, "content"):
            output = output.content
        else:
            output = str(output)

    # Saving memory
    await save_memory_to_thread(thread_id)
    
    return output, context

@cl.step(name = "Đang bổ sung thông tin", type = "process")
async def enhanced_llm_answer(transcription: str, attachment: list = []):
    answer, context = await generate_llm_answer(transcription, attachment)
    answer = answer.replace('\xa0', ' ')

    answer = inject_images_into_answer(answer)
    answer = fix_markdown_spacing(answer)
    answer = limit_markdown_tables(answer)

    refs = reference_formater(context)
    suggests = await generate_rcm_questions(answer)

    return answer, refs, suggest_element_wrap(suggests)


async def answer_streaming_ui(msg : cl.Message, answer : str, refs : str|None):
    # chunk_size = 80
    for token in answer:
        await msg.stream_token(token)

    await msg.stream_token("\n\n────────────────────────────\n\n")

    if refs:
        await msg.stream_token(refs + "\n\n────────────────────────────\n\n")

    await msg.send()
    await msg.update()
    

def suggest_element_wrap(suggest : list[str]):
    return cl.CustomElement(name="FollowUpSuggestions", props={"suggestions": suggest})
    
            