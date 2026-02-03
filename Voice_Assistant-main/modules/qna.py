from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from logger import CustomLogger 
from prompts.qna_prompts import qna_prompt_template

class QnAModule:
    def __init__(self, api_key):
        self.logger = CustomLogger().get_logger()
        self.llm = ChatGroq(
            api_key=api_key,
            model="llama-3.1-8b-instant",
            temperature=0.2 # Slightly higher for more natural Q&A
        )
        # Store history as a list of message objects
        self.qa_history = []
        self.logger.info("QnAModule fully initialized.")

    def handle_qna(self, user_input):
        try:
            # 1. Build the message list starting with a System Instruction
            messages = [
                SystemMessage(content="You are a helpful and concise voice assistant. Answer the user's question clearly.")
            ]
            
            # 2. Add last 5 turns of history to keep context but save tokens
            messages.extend(self.qa_history[-10:])
            
            # 3. Add current user input
            messages.append(HumanMessage(content=user_input))

            # 4. Invoke LLM
            response = self.llm.invoke(messages)
            answer = response.content

            # 5. Update history
            self.qa_history.append(HumanMessage(content=user_input))
            self.qa_history.append(AIMessage(content=answer))

            self.logger.info(f"QnA processed. Answer length: {len(answer)}")
            return answer

        except Exception as e:
            self.logger.error(f"QnA Error: {e}")
            return "I ran into an issue while looking that up for you."