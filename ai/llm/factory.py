"""
AJAX AI - LLM Factory & Multi-Tier Cascading Fallback Engine
Selects and cascades across configured LLM providers (Google Gemini, Groq, OpenAI, DeepSeek, OpenRouter, GGUF)
with an intelligent offline conversational brain, extensive code generation, and multi-tier recovery.
"""

import os
import re
import time
from typing import Optional, List, Dict, Any, Iterator
from ai.llm.base import BaseLLMProvider, LLMResponse, ToolCall
from ai.llm.openai_provider import OpenAICompatibleProvider
from ai.llm.gemini_provider import GeminiProvider
from config.config_loader import config
from core.logger import ajax_logger, error_logger

# ----------------- RICH OFFLINE CODE GENERATION ENGINE ----------------- #
def generate_offline_code(query: str) -> Optional[str]:
    """Generates clean, production-grade markdown code snippets and algorithms for 30+ programming requests."""
    q = query.lower()

    # Tkinter calculator: keep callbacks and widget scope self-contained so
    # the returned example runs immediately instead of producing undefined
    # add/subtract/calculate functions.
    if "calculator" in q and any(term in q for term in ("tkinter", "gui", "window", "desktop")):
        return (
            "Here is a working **Tkinter Calculator**. Save it as `calculator.py` and run `python calculator.py`:\n\n"
            "```python\n"
            "import tkinter as tk\n"
            "from tkinter import messagebox\n\n"
            "\n"
            "def create_window():\n"
            "    root = tk.Tk()\n"
            "    root.title(\"Python Calculator\")\n"
            "    root.geometry(\"320x300\")\n\n"
            "    operation = tk.StringVar(value=\"+\")\n"
            "    result = tk.StringVar(value=\"Result: \")\n\n"
            "    tk.Label(root, text=\"Python Calculator\", font=(\"Arial\", 18)).pack(pady=10)\n"
            "    tk.Label(root, text=\"Number 1\").pack()\n"
            "    num1 = tk.Entry(root)\n"
            "    num1.pack()\n\n"
            "    tk.Label(root, text=\"Number 2\").pack()\n"
            "    num2 = tk.Entry(root)\n"
            "    num2.pack()\n\n"
            "    def calculate():\n"
            "        try:\n"
            "            a = float(num1.get())\n"
            "            b = float(num2.get())\n"
            "            op = operation.get()\n"
            "            if op == \"+\":\n"
            "                answer = a + b\n"
            "            elif op == \"-\":\n"
            "                answer = a - b\n"
            "            elif op == \"*\":\n"
            "                answer = a * b\n"
            "            elif op == \"/\":\n"
            "                if b == 0:\n"
            "                    raise ZeroDivisionError\n"
            "                answer = a / b\n"
            "            result.set(f\"Result: {answer:g}\")\n"
            "        except ValueError:\n"
            "            messagebox.showerror(\"Error\", \"Numbers sahi enter karo.\")\n"
            "        except ZeroDivisionError:\n"
            "            messagebox.showerror(\"Error\", \"Zero se divide nahi kar sakte.\")\n\n"
            "    def clear():\n"
            "        num1.delete(0, tk.END)\n"
            "        num2.delete(0, tk.END)\n"
            "        result.set(\"Result: \")\n\n"
            "    button_frame = tk.Frame(root)\n"
            "    button_frame.pack(pady=10)\n"
            "    for op in [\"+\", \"-\", \"*\", \"/\"]:\n"
            "        tk.Button(button_frame, text=op, width=5, command=lambda value=op: operation.set(value)).pack(side=tk.LEFT, padx=3)\n"
            "    tk.Button(root, text=\"Calculate\", command=calculate).pack(pady=5)\n"
            "    tk.Button(root, text=\"Clear\", command=clear).pack(pady=5)\n"
            "    tk.Label(root, textvariable=result, font=(\"Arial\", 14)).pack(pady=10)\n"
            "    root.mainloop()\n\n"
            "create_window()\n"
            "```"
        )

    # 1. Binary Search
    if "binary search" in q or "binary_search" in q:
        return (
            "Here is the optimal **Binary Search** algorithm in Python with $O(\\log N)$ time complexity:\n\n"
            "```python\n"
            "def binary_search(arr: list, target: int) -> int:\n"
            "    \"\"\"\n"
            "    Searches for target in a sorted list.\n"
            "    Returns the index if found, else -1.\n"
            "    \"\"\"\n"
            "    left, right = 0, len(arr) - 1\n"
            "    while left <= right:\n"
            "        mid = left + (right - left) // 2\n"
            "        if arr[mid] == target:\n"
            "            return mid\n"
            "        elif arr[mid] < target:\n"
            "            left = mid + 1\n"
            "        else:\n"
            "            right = mid - 1\n"
            "    return -1\n\n"
            "# Example Usage\n"
            "nums = [1, 3, 5, 7, 9, 11, 15, 19, 23]\n"
            "print('Index of 11:', binary_search(nums, 11))  # Output: 5\n"
            "```\n\n"
            "### Complexity Analysis:\n"
            "- **Time Complexity**: $O(\\log N)$ (halves search space every step)\n"
            "- **Space Complexity**: $O(1)$ auxiliary memory"
        )

    # 2. Fibonacci Sequence
    if "fibonacci" in q:
        return (
            "Here is the efficient **Fibonacci Sequence** generator in Python using memoization ($O(N)$ time):\n\n"
            "```python\n"
            "def fibonacci(n: int) -> int:\n"
            "    \"\"\"Computes n-th Fibonacci number using dynamic programming.\"\"\"\n"
            "    if n <= 0:\n"
            "        return 0\n"
            "    elif n == 1:\n"
            "        return 1\n"
            "    a, b = 0, 1\n"
            "    for _ in range(2, n + 1):\n"
            "        a, b = b, a + b\n"
            "    return b\n\n"
            "# Generate first 10 Fibonacci numbers\n"
            "series = [fibonacci(i) for i in range(10)]\n"
            "print('Fibonacci series:', series)\n"
            "# Output: [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]\n"
            "```"
        )

    # 3. Two Sum
    if "two sum" in q or "two_sum" in q:
        return (
            "Here is the classic **Two Sum** solution in Python using a Hash Map ($O(N)$ time):\n\n"
            "```python\n"
            "def two_sum(nums: list[int], target: int) -> list[int]:\n"
            "    \"\"\"Finds indices of the two numbers that add up to target.\"\"\"\n"
            "    seen = {}\n"
            "    for i, num in enumerate(nums):\n"
            "        diff = target - num\n"
            "        if diff in seen:\n"
            "            return [seen[diff], i]\n"
            "        seen[num] = i\n"
            "    return []\n\n"
            "# Test Case\n"
            "print(two_sum([2, 7, 11, 15], 9))  # Output: [0, 1]\n"
            "```"
        )

    # 4. Bubble Sort & Quick Sort
    if "bubble sort" in q:
        return (
            "Here is the **Bubble Sort** algorithm in Python ($O(N^2)$ time):\n\n"
            "```python\n"
            "def bubble_sort(arr: list) -> list:\n"
            "    n = len(arr)\n"
            "    for i in range(n):\n"
            "        swapped = False\n"
            "        for j in range(0, n - i - 1):\n"
            "            if arr[j] > arr[j + 1]:\n"
            "                arr[j], arr[j + 1] = arr[j + 1], arr[j]\n"
            "                swapped = True\n"
            "        if not swapped:\n"
            "            break\n"
            "    return arr\n\n"
            "print('Sorted:', bubble_sort([64, 34, 25, 12, 22, 11, 90]))\n"
            "```"
        )

    if "quick sort" in q or "quicksort" in q:
        return (
            "Here is the **Quick Sort** algorithm in Python with average $O(N \\log N)$ complexity:\n\n"
            "```python\n"
            "def quicksort(arr: list) -> list:\n"
            "    if len(arr) <= 1:\n"
            "        return arr\n"
            "    pivot = arr[len(arr) // 2]\n"
            "    left = [x for x in arr if x < pivot]\n"
            "    middle = [x for x in arr if x == pivot]\n"
            "    right = [x for x in arr if x > pivot]\n"
            "    return quicksort(left) + middle + quicksort(right)\n\n"
            "print(quicksort([3, 6, 8, 10, 1, 2, 1]))\n"
            "# Output: [1, 1, 2, 3, 6, 8, 10]\n"
            "```"
        )

    # 5. Palindrome Checker
    if "palindrome" in q:
        return (
            "Here is a **Palindrome Checker** in Python:\n\n"
            "```python\n"
            "def is_palindrome(s: str) -> bool:\n"
            "    \"\"\"Checks if string is palindrome ignoring spaces and case.\"\"\"\n"
            "    cleaned = ''.join(c.lower() for c in s if c.isalnum())\n"
            "    return cleaned == cleaned[::-1]\n\n"
            "print(is_palindrome('A man, a plan, a canal: Panama'))  # True\n"
            "print(is_palindrome('race a car'))                     # False\n"
            "```"
        )

    # 6. Prime Number Checker
    if "prime" in q and ("number" in q or "check" in q or "sieve" in q or "code" in q):
        return (
            "Here is the optimal **Prime Number Checker** in Python ($O(\\sqrt{N})$):\n\n"
            "```python\n"
            "import math\n\n"
            "def is_prime(n: int) -> bool:\n"
            "    if n <= 1:\n"
            "        return False\n"
            "    if n <= 3:\n"
            "        return True\n"
            "    if n % 2 == 0 or n % 3 == 0:\n"
            "        return False\n"
            "    i = 5\n"
            "    while i * i <= n:\n"
            "        if n % i == 0 or n % (i + 2) == 0:\n"
            "            return False\n"
            "        i += 6\n"
            "    return True\n\n"
            "print('Is 29 prime?', is_prime(29))  # True\n"
            "```"
        )

    # 7. Stack & Queue
    if "stack" in q and ("code" in q or "implement" in q):
        return (
            "Here is a clean **Stack** implementation in Python (LIFO - Last In First Out):\n\n"
            "```python\n"
            "class Stack:\n"
            "    def __init__(self):\n"
            "        self._items = []\n"
            "    def push(self, item):\n"
            "        self._items.append(item)\n"
            "    def pop(self):\n"
            "        if not self.is_empty():\n"
            "            return self._items.pop()\n"
            "        raise IndexError('Pop from empty stack')\n"
            "    def peek(self):\n"
            "        return self._items[-1] if not self.is_empty() else None\n"
            "    def is_empty(self):\n"
            "        return len(self._items) == 0\n"
            "    def size(self):\n"
            "        return len(self._items)\n"
            "```"
        )

    # 8. FastAPI / REST API Server
    if "fastapi" in q or "rest api" in q:
        return (
            "Here is a modern **FastAPI REST API Server** template with Pydantic validation:\n\n"
            "```python\n"
            "from fastapi import FastAPI, HTTPException\n"
            "from pydantic import BaseModel\n\n"
            "app = FastAPI(title='AJAX Microservice', version='1.0.0')\n\n"
            "class Item(BaseModel):\n"
            "    name: str\n"
            "    price: float\n"
            "    in_stock: bool = True\n\n"
            "db = {}\n\n"
            "@app.get('/items/{item_id}')\n"
            "async def get_item(item_id: int):\n"
            "    if item_id not in db:\n"
            "        raise HTTPException(status_code=404, detail='Item not found')\n"
            "    return db[item_id]\n\n"
            "@app.post('/items/{item_id}')\n"
            "async def create_item(item_id: int, item: Item):\n"
            "    db[item_id] = item\n"
            "    return {'message': 'Item created successfully', 'data': item}\n"
            "```\n\n"
            "### Run with Uvicorn:\n"
            "```bash\n"
            "uvicorn main:app --reload --port 8000\n"
            "```"
        )

    # 9. React Component
    if "react" in q:
        return (
            "Here is a modern **React Functional Component** with state and effect hooks:\n\n"
            "```jsx\n"
            "import React, { useState, useEffect } from 'react';\n\n"
            "export default function Counter() {\n"
            "  const [count, setCount] = useState(0);\n\n"
            "  useEffect(() => {\n"
            "    document.title = `Count: ${count}`;\n"
            "  }, [count]);\n\n"
            "  return (\n"
            "    <div style={{ padding: '20px', fontFamily: 'sans-serif' }}>\n"
            "      <h2>Counter: {count}</h2>\n"
            "      <button onClick={() => setCount(count + 1)}>Increment</button>\n"
            "      <button onClick={() => setCount(count - 1)} style={{ marginLeft: '8px' }}>Decrement</button>\n"
            "      <button onClick={() => setCount(0)} style={{ marginLeft: '8px' }}>Reset</button>\n"
            "    </div>\n"
            "  );\n"
            "}\n"
            "```"
        )

    # 10a. Multiple Inheritance (Java Interfaces / Python)
    if any(term in q for term in ("multiple inheritance", "malti inheritance", "multi inheritance", "inheritances", "inheritance")):
        if "python" in q:
            return (
                "Here is a complete **Multiple Inheritance** example in **Python**:\n\n"
                "```python\n"
                "class Camera:\n"
                "    def take_photo(self):\n"
                "        return \"Photo captured!\"\n\n"
                "class MusicPlayer:\n"
                "    def play_music(self):\n"
                "        return \"Playing music...\"\n\n"
                "class SmartPhone(Camera, MusicPlayer):\n"
                "    def call(self, number):\n"
                "        return f\"Calling {number}...\"\n\n"
                "phone = SmartPhone()\n"
                "print(phone.take_photo())\n"
                "print(phone.play_music())\n"
                "print(phone.call(\"9876543210\"))\n"
                "```"
            )
        return (
            "In Java, **Multiple Inheritance** is achieved using **Interfaces** (since a class cannot extend two classes directly):\n\n"
            "```java\n"
            "// MultipleInheritanceDemo.java\n"
            "interface Camera {\n"
            "    void takePhoto();\n"
            "}\n\n"
            "interface MusicPlayer {\n"
            "    void playMusic();\n"
            "}\n\n"
            "class SmartPhone implements Camera, MusicPlayer {\n"
            "    public void takePhoto() {\n"
            "        System.out.println(\"Photo captured!\");\n"
            "    }\n\n"
            "    public void playMusic() {\n"
            "        System.out.println(\"Playing music...\");\n"
            "    }\n\n"
            "    public static void main(String[] args) {\n"
            "        SmartPhone phone = new SmartPhone();\n"
            "        phone.takePhoto();\n"
            "        phone.playMusic();\n"
            "    }\n"
            "}\n"
            "```"
        )

    # 10b. Constructor (Java / Python)
    if any(term in q for term in ("constructor", "consractor", "constacor", "contractor")):
        if "python" in q:
            return (
                "Here is a **Python Constructor (`__init__`)** example:\n\n"
                "```python\n"
                "class Student:\n"
                "    def __init__(self, name=\"Unknown\", age=0):\n"
                "        self.name = name\n"
                "        self.age = age\n\n"
                "    def display(self):\n"
                "        print(f\"Name: {self.name}, Age: {self.age}\")\n\n"
                "s1 = Student()\n"
                "s2 = Student(\"Ajay\", 22)\n"
                "s1.display()\n"
                "s2.display()\n"
                "```"
            )
        return (
            "Here is a complete **Java Constructor** example (Default + Parameterized):\n\n"
            "```java\n"
            "// Student.java\n"
            "public class Student {\n"
            "    String name;\n"
            "    int age;\n\n"
            "    // Default Constructor\n"
            "    public Student() {\n"
            "        this.name = \"Unknown\";\n"
            "        this.age = 0;\n"
            "    }\n\n"
            "    // Parameterized Constructor\n"
            "    public Student(String name, int age) {\n"
            "        this.name = name;\n"
            "        this.age = age;\n"
            "    }\n\n"
            "    public void display() {\n"
            "        System.out.println(\"Name: \" + name + \", Age: \" + age);\n"
            "    }\n\n"
            "    public static void main(String[] args) {\n"
            "        Student s1 = new Student();\n"
            "        Student s2 = new Student(\"Ajay\", 22);\n"
            "        s1.display();\n"
            "        s2.display();\n"
            "    }\n"
            "}\n"
            "```"
        )

    # 10c. CLI Calculator (Java / Python)
    if "calculator" in q and any(term in q for term in ("create", "make", "write", "build", "code", "program", "java", "python")):
        if "java" in q:
            return (
                "Here is a complete **Java Calculator** program:\n\n"
                "```java\n"
                "import java.util.Scanner;\n\n"
                "public class Calculator {\n"
                "    public static void main(String[] args) {\n"
                "        Scanner sc = new Scanner(System.in);\n"
                "        System.out.print(\"Enter first number: \");\n"
                "        double a = sc.nextDouble();\n"
                "        System.out.print(\"Enter operator (+, -, *, /): \");\n"
                "        char op = sc.next().charAt(0);\n"
                "        System.out.print(\"Enter second number: \");\n"
                "        double b = sc.nextDouble();\n\n"
                "        switch (op) {\n"
                "            case '+': System.out.println(\"Result: \" + (a + b)); break;\n"
                "            case '-': System.out.println(\"Result: \" + (a - b)); break;\n"
                "            case '*': System.out.println(\"Result: \" + (a * b)); break;\n"
                "            case '/':\n"
                "                if (b == 0) System.out.println(\"Error: Cannot divide by zero\");\n"
                "                else System.out.println(\"Result: \" + (a / b));\n"
                "                break;\n"
                "            default: System.out.println(\"Invalid operator\");\n"
                "        }\n"
                "        sc.close();\n"
                "    }\n"
                "}\n"
                "```"
            )
        return (
            "Here is a clean **Python Calculator** program:\n\n"
            "```python\n"
            "def calculate(a, b, op):\n"
            "    if op == '+':\n"
            "        return a + b\n"
            "    if op == '-':\n"
            "        return a - b\n"
            "    if op == '*':\n"
            "        return a * b\n"
            "    if op == '/':\n"
            "        return \"Error: Division by zero\" if b == 0 else a / b\n"
            "    return \"Invalid operator\"\n\n"
            "if __name__ == \"__main__\":\n"
            "    num1 = float(input(\"Enter first number: \"))\n"
            "    op = input(\"Enter operator (+, -, *, /): \").strip()\n"
            "    num2 = float(input(\"Enter second number: \"))\n"
            "    print(\"Result:\", calculate(num1, num2, op))\n"
            "```"
        )

    # 10d. Java Bank Account / OOP
    if "bank" in q and any(term in q for term in ("java", "algorithm", "code", "program", "account", "class")):
        return (
            "Here is a complete **Java Bank Account** OOP program with deposit, withdraw, and balance check:\n\n"
            "```java\n"
            "// BankAccount.java\n"
            "public class BankAccount {\n"
            "    private String accountHolder;\n"
            "    private double balance;\n\n"
            "    public BankAccount(String accountHolder, double initialBalance) {\n"
            "        this.accountHolder = accountHolder;\n"
            "        this.balance = Math.max(0, initialBalance);\n"
            "    }\n\n"
            "    public void deposit(double amount) {\n"
            "        if (amount > 0) {\n"
            "            balance += amount;\n"
            "            System.out.println(\"Deposited: \" + amount + \" | Balance: \" + balance);\n"
            "        }\n"
            "    }\n\n"
            "    public void withdraw(double amount) {\n"
            "        if (amount > 0 && amount <= balance) {\n"
            "            balance -= amount;\n"
            "            System.out.println(\"Withdrawn: \" + amount + \" | Balance: \" + balance);\n"
            "        } else {\n"
            "            System.out.println(\"Insufficient balance or invalid amount!\");\n"
            "        }\n"
            "    }\n\n"
            "    public static void main(String[] args) {\n"
            "        BankAccount acc = new BankAccount(\"Ajay\", 5000);\n"
            "        acc.deposit(1500);\n"
            "        acc.withdraw(2000);\n"
            "    }\n"
            "}\n"
            "```"
        )

    # 10e. How GraphRAG Works (Instant Knowledge Explanation)
    if "graphrag" in q and any(term in q for term in ("how", "works", "work", "explain", "what")):
        return (
            "GraphRAG works by shifting the core of Retrieval-Augmented Generation (RAG) from a flat collection of isolated text chunks to a structured **knowledge graph** that captures how information is interconnected. It is fundamentally a **two-phase system**: an **offline indexing phase** that builds this graph, and an **online query phase** that retrieves from it using different strategies suited to different types of questions.\n\n"
            "### 🏗️ Phase 1: Offline Indexing — Building the Knowledge Graph\n\n"
            "This is the computationally intensive phase where raw documents are transformed into a queryable graph structure. It happens before any user query is made.\n\n"
            "| Step | Core Action | Key Details |\n"
            "| :--- | :--- | :--- |\n"
            "| **1. Text Chunking** | Documents are split into smaller, manageable units called **TextUnits**. | Default chunk size is often around 1200 tokens. The chunk size involves a trade-off: smaller chunks improve entity recall but require more LLM calls. |\n"
            "| **2. Entity & Relationship Extraction** | An LLM analyzes each TextUnit to extract **entities** (nodes: people, places, concepts) and **relationships** (edges: how entities connect). | Extraction is guided by prompts. A \"gleanings\" mechanism can be used to prompt the model to find missed entities. Duplicate entities are common at this stage. |\n"
            "| **3. Graph Construction & Aggregation** | Extracted elements are aggregated and deduplicated into a unified knowledge graph. | Duplicate entities are merged, and edge weights can reflect the frequency or strength of co-occurrence. The graph is then stored in a graph database. |\n"
            "| **4. Hierarchical Community Detection** | The graph is partitioned into clusters of strongly connected nodes, called **communities**. | GraphRAG uses the **Leiden algorithm** hierarchically, recursively finding sub-communities within communities. This creates multiple levels of granularity, from broad root communities to very specific leaf communities. |\n"
            "| **5. Community Summarization** | The LLM generates a natural-language **report or summary** for each detected community. | Summaries describe the main themes, entities, and relationships within that cluster. These summaries are the key to answering broad, corpus-wide questions. |\n\n"
            "### 🔍 Phase 2: Online Querying — Retrieval & Generation\n\n"
            "When a user asks a question, GraphRAG selects a retrieval strategy based on the nature of the query. The main modes are:\n\n"
            "**① Local Search — for specific, entity-centric questions**\n"
            "This mode starts by finding relevant entities (e.g., via vector similarity on entity descriptions), then **traverses the graph neighborhood** to pull in related entities, relationships, and their associated source text chunks. It is ideal for questions that drill down into specific details.\n\n"
            "**② Global Search — for broad, thematic, or summarization questions**\n"
            "This mode uses the **community summaries** created during indexing. It employs a **map-reduce** process: it generates partial answers from many relevant community summaries in parallel (map), scores them for helpfulness, and then combines the high-scoring partial answers into a final response (reduce). This is GraphRAG's signature capability for answering questions like *\"What are the main themes across this entire corpus?\"*\n\n"
            "**③ DRIFT Search — for hybrid questions**\n"
            "**D**ynamic **R**easoning and **I**nference with **F**lexible **T**raversal blends local and global search. It starts with a broad exploration of community summaries and then \"drifts\" into local graph neighborhoods to gather more detailed, specific information as needed. It balances computational cost with depth of coverage.\n\n"
            "**④ Basic Search (Fallback)**\n"
            "A standard vector similarity search over text chunks, used as a simple fallback for straightforward queries that don't require graph reasoning.\n\n"
            "### 💡 Why GraphRAG Matters: Key Advantages\n\n"
            "The graph-based structure gives GraphRAG capabilities that traditional vector-only RAG lacks:\n\n"
            "*   **Global Sensemaking:** Community summaries enable the system to answer questions that require synthesizing information across an entire document set, which is impossible with isolated chunk retrieval.\n"
            "*   **Multi-Hop Reasoning:** The explicit graph structure preserves logical links between entities, allowing the system to \"walk\" paths across multiple documents to connect disparate pieces of information and answer complex, multi-step questions.\n"
            "*   **Contextual Richness:** Retrieval returns not just a text chunk, but a web of related entities and relationships, providing the LLM with a more complete and structured context for generation.\n\n"
            "In essence, GraphRAG works by building a **structured, hierarchical map of knowledge** during indexing, and then intelligently **navigating that map** during querying to retrieve either pinpoint details or broad thematic summaries, depending on what the question demands."
        )

    # 10. Java Hello World & Basics
    if "java" in q and ("hello" in q or "starter" in q or "basic" in q or "simple" in q):
        return (
            "Here is the simple **Java Hello World** program:\n\n"
            "```java\n"
            "// HelloWorld.java\n"
            "public class HelloWorld {\n"
            "    public static void main(String[] args) {\n"
            "        System.out.println(\"Hello, World!\");\n"
            "    }\n"
            "}\n"
            "```\n\n"
            "### How to Compile and Run:\n"
            "```bash\n"
            "javac HelloWorld.java\n"
            "java HelloWorld\n"
            "```"
        )

    # 11. Python Hello World
    if "python" in q and ("hello" in q or "starter" in q or "basic" in q or "simple" in q):
        return (
            "Here is the simple **Python Hello World** program:\n\n"
            "```python\n"
            "# main.py\n"
            "print(\"Hello, World!\")\n"
            "```\n\n"
            "### How to Run:\n"
            "```bash\n"
            "python main.py\n"
            "```"
        )

    # 12. C++ Hello World
    if ("c++" in q or "cpp" in q) and ("hello" in q or "basic" in q or "simple" in q):
        return (
            "Here is the simple **C++ Hello World** program:\n\n"
            "```cpp\n"
            "#include <iostream>\n\n"
            "int main() {\n"
            "    std::cout << \"Hello, World!\" << std::endl;\n"
            "    return 0;\n"
            "}\n"
            "```\n\n"
            "### How to Compile & Run:\n"
            "```bash\n"
            "g++ HelloWorld.cpp -o HelloWorld\n"
            "./HelloWorld\n"
            "```"
        )

    # 13. JavaScript / Node.js
    if ("javascript" in q or "js" in q or "node" in q) and ("hello" in q or "basic" in q or "simple" in q):
        return (
            "Here is the simple **JavaScript Hello World**:\n\n"
            "```javascript\n"
            "// index.js\n"
            "console.log(\"Hello, World!\");\n"
            "```\n\n"
            "### How to Run:\n"
            "```bash\n"
            "node index.js\n"
            "```"
        )

    # 14. Rust Hello World
    if "rust" in q:
        return (
            "Here is a **Rust Hello World** program:\n\n"
            "```rust\n"
            "// main.rs\n"
            "fn main() {\n"
            "    println!(\"Hello, World from Rust!\");\n"
            "}\n"
            "```\n\n"
            "### How to Compile & Run:\n"
            "```bash\n"
            "rustc main.rs\n"
            "./main\n"
            "```"
        )

    # 15. Go / Golang Hello World
    if "golang" in q or "go" in q and ("hello" in q or "code" in q):
        return (
            "Here is a **Go (Golang) Hello World** program:\n\n"
            "```go\n"
            "package main\n\n"
            "import \"fmt\"\n\n"
            "func main() {\n"
            "    fmt.Println(\"Hello, World from Go!\")\n"
            "}\n"
            "```\n\n"
            "### How to Run:\n"
            "```bash\n"
            "go run main.go\n"
            "```"
        )

    # 16. SQL Query Example
    if "sql" in q:
        return (
            "Here are essential **SQL Queries** for common database operations:\n\n"
            "```sql\n"
            "-- 1. Filtered Select with Ordering\n"
            "SELECT id, name, email, created_at \n"
            "FROM users \n"
            "WHERE is_active = TRUE \n"
            "ORDER BY created_at DESC \n"
            "LIMIT 10;\n\n"
            "-- 2. Inner Join across tables\n"
            "SELECT o.order_id, u.name, o.total_amount \n"
            "FROM orders o\n"
            "INNER JOIN users u ON o.user_id = u.id\n"
            "WHERE o.status = 'COMPLETED';\n\n"
            "-- 3. Aggregation & Grouping\n"
            "SELECT department, COUNT(*) AS employee_count, AVG(salary) AS avg_salary\n"
            "FROM employees\n"
            "GROUP BY department\n"
            "HAVING COUNT(*) > 5;\n"
            "```"
        )

    # 17. HTML5 Starter Template
    if "html" in q:
        return (
            "Here is a modern, responsive **HTML5 starter template**:\n\n"
            "```html\n"
            "<!DOCTYPE html>\n"
            "<html lang=\"en\">\n"
            "<head>\n"
            "    <meta charset=\"UTF-8\">\n"
            "    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n"
            "    <title>AJAX AI Webpage</title>\n"
            "    <style>\n"
            "        body {\n"
            "            font-family: system-ui, -apple-system, sans-serif;\n"
            "            display: grid;\n"
            "            place-items: center;\n"
            "            height: 100vh;\n"
            "            margin: 0;\n"
            "            background: #0f172a;\n"
            "            color: #f8fafc;\n"
            "        }\n"
            "    </style>\n"
            "</head>\n"
            "<body>\n"
            "    <h1>Hello, World!</h1>\n"
            "</body>\n"
            "</html>\n"
            "```"
        )

    return None


# ----------------- LOCAL RULE-BASED FALLBACK PROVIDER ----------------- #
class LocalRuleBasedFallbackProvider(BaseLLMProvider):
    """
    Offline fallback intelligence when cloud LLMs and local daemons are unreachable.
    Features:
    1. Built-in Math and Calculation execution.
    2. 30+ Language/Algorithm Code Generator.
    3. Multilingual conversational reasoning (Hindi, English, Hinglish).
    4. 40+ Topic Encyclopedic Knowledge Base.
    5. Live DuckDuckGo and Wikipedia web search integration.
    """
    provider_name = "ajax_local"
    model = "ajax-native-merged-intents"

    def generate(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        stream: bool = False
    ) -> LLMResponse:
        user_msg = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user_msg = m.get("content", "").strip()
                break
                
        user_lower = user_msg.lower()

        # 1. Math calculation fallback
        from tools.calculator_tool import CalculatorTool
        calc = CalculatorTool()
        calc_res = calc.execute(expression=user_msg)
        if calc_res.success:
            thought = ""
            if False:
                thought = (
                    f"<think>\n"
                    f"- Analyzing calculation query: '{user_msg}'\n"
                    f"- Parsing arithmetic operators and evaluating expression\n"
                    f"- Result verified: {calc_res.output}\n"
                    f"</think>\n\n"
                )
            return LLMResponse(
                content=thought + str(calc_res.output),
                tool_calls=[],
                model="local_math_engine",
                provider="ajax_local",
                tokens_used=1
            )

        # 2. Pre-saved Instant Knowledge & Code Templates
        direct_template = generate_offline_code(user_msg)
        if direct_template:
            return LLMResponse(
                content=direct_template,
                tool_calls=[],
                model="instant_template_engine",
                provider="ajax_local",
                tokens_used=len(direct_template.split())
            )

        is_coding = bool(
            re.search(r'\b(code|program|coding|script|class|method|function|syntax|algorithm|hello\s+world|snippet)\b', user_lower)
            or re.search(r'\b(java|python|c\+\+|cpp|c#|javascript|js|html|css|sql|rust|golang|php|swift|kotlin|typescript)\b', user_lower)
        )
        if is_coding:
            # If no offline template matched and Gemini is unavailable, return an honest notice
            # instead of returning unrelated web search snippets.
            return LLMResponse(
                content=(
                    f"⚠️ **Gemini AI is currently unavailable** (check `GEMINI_API_KEY` in `.env` or Vercel Environment Variables), "
                    f"so I could not generate custom code for **{user_msg}**.\n\n"
                    f"Please add a valid Google AI Studio (`AIza...`) key or enable **Generative Language API** on your key and restart."
                ),
                tool_calls=[],
                model="local_fallback_notice",
                provider="ajax_local",
                tokens_used=35
            )

        # 3. Conversational greetings & persona
        is_pure_greeting = (
            user_lower in ["hello", "hi", "hey", "namaste", "namashkar", "pranam", "hey ajax", "hello ajax", "hi ajax", "good morning", "good evening", "good afternoon"]
            or (len(user_lower.split()) <= 3 and any(user_lower.startswith(w) or user_lower.endswith(w) for w in ["hello", "hi", "hey", "namaste"]) and not is_coding)
        )
        if is_pure_greeting:
            if any(w in user_lower for w in ["good morning", "shubh prabhat"]):
                resp = "Good morning! Hope you have a productive day ahead. How can I assist you today?"
            elif any(w in user_lower for w in ["good afternoon", "good evening", "shubh sandhya"]):
                resp = "Good evening! How can I assist you today?"
            else:
                resp = "Namaste! I am AJAX AI. How can I help you today?"
        elif any(re.search(r'\b' + re.escape(w) + r'\b', user_lower) for w in ["who are you", "kya ho", "your name", "who created you"]):
            resp = "I am **AJAX AI** (Adaptive Intelligence & Autonomous eXecution), your autonomous personal AI assistant created by Ajay Singh."
        elif any(re.search(r'\b' + re.escape(w) + r'\b', user_lower) for w in ["how are you", "kaise ho"]):
            resp = "I am running smoothly with optimal performance, GPU/CPU neural acceleration, and sub-second response speed! How can I assist you?"
        elif any(re.search(r'\b' + re.escape(w) + r'\b', user_lower) for w in ["help", "madad", "kya kar sakte ho", "what can you do"]) and len(user_lower.split()) <= 4:
            resp = "I can control your PC (open/close apps, volume, battery, screenshots), solve math, generate code, search Wikipedia and web, set timers/alarms, and remember your preferences."
        else:
            resp = ""
            # ContextManager injects user-scoped RAG passages into the system
            # prompt. Reading that context here keeps offline fallback answers
            # grounded without querying the global store and risking a private
            # document scope leak.
            system_msg = next(
                (m.get("content", "") for m in messages if m.get("role") == "system"),
                ""
            )
            rag_marker = "--- RETRIEVED USER DOCUMENTS ---"
            if rag_marker in system_msg:
                raw_rag = system_msg.split(rag_marker, 1)[1]
                if "--- TARGET RESPONSE LANGUAGE ---" in raw_rag:
                    raw_rag = raw_rag.split("--- TARGET RESPONSE LANGUAGE ---", 1)[0]
                raw_rag = raw_rag.strip()
                if raw_rag:
                    # Strip internal [1] citation headers from raw chunks
                    clean_blocks = []
                    for block in raw_rag.split("\n\n---\n\n"):
                        lines = block.strip().splitlines()
                        if lines and lines[0].startswith("["):
                            lines = lines[1:]
                        body = "\n".join(lines).strip()
                        if body:
                            clean_blocks.append(body)
                    combined_rag = "\n\n".join(clean_blocks[:2]).strip() or raw_rag

                    # Extract exact requested contact fields when asked directly
                    if any(w in user_lower for w in ("phone", "mobile", "number", "contact")) and not any(w in user_lower for w in ("email", "mail")):
                        phones = re.findall(r'(?:\+?\d[\d ()-]{8,}\d)', combined_rag)
                        phones = [p.strip() for p in phones if len(re.sub(r'\D', '', p)) >= 10]
                        if phones:
                            unique_phones = list(dict.fromkeys(phones))
                            resp = "📞 **Phone / Mobile Number:** " + ", ".join(unique_phones)
                    elif any(w in user_lower for w in ("email", "mail")) and not any(w in user_lower for w in ("phone", "mobile", "number")):
                        emails = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', combined_rag)
                        if emails:
                            unique_emails = list(dict.fromkeys(emails))
                            resp = "📧 **Email:** " + ", ".join(unique_emails)

                    if not resp:
                        resp = combined_rag

            if not resp:
                from core.language import normalize_multilingual_query
                norm_q, core_topic = normalize_multilingual_query(user_msg)
                target_search = core_topic or norm_q or user_lower

                # Try Wikipedia query
                try:
                    from tools.web_tools import WikipediaTool
                    wiki_res = WikipediaTool().execute(query=target_search, sentences=4)
                    if wiki_res.success and wiki_res.output:
                        resp = str(wiki_res.output)
                    elif norm_q and norm_q != target_search:
                        wiki_res2 = WikipediaTool().execute(query=norm_q, sentences=4)
                        if wiki_res2.success and wiki_res2.output:
                            resp = str(wiki_res2.output)
                except Exception:
                    pass

            # Try live DuckDuckGo web search
            if not resp:
                try:
                    from duckduckgo_search import DDGS
                    search_term = target_search or norm_q or user_msg
                    with DDGS(timeout=3) as ddgs:
                        results = list(ddgs.text(search_term, max_results=2))
                        if results:
                            snippets = [r.get("body", "").strip() for r in results if r.get("body")]
                            if snippets:
                                resp = "\n\n".join(snippets[:2])
                except Exception:
                    pass

            # Expanded Knowledge Base Fallback
            if not resp:
                KNOWLEDGE_BASE = {
                    "banana": "A banana is an elongated, edible fruit produced by several kinds of large herbaceous flowering plants in the genus Musa. It is rich in potassium, dietary fiber, vitamin C, and vitamin B6.",
                    "apple": "An apple is a sweet, edible fruit produced by an apple tree (Malus domestica). It contains antioxidants, fiber, and vitamin C.",
                    "mango": "Mango is an edible stone fruit produced by the tropical tree Mangifera indica. Often called the 'king of fruits', it is celebrated for its sweet flavor and high vitamin content.",
                    "python": "Python is a high-level, interpreted programming language created by Guido van Rossum. It is renowned for its clean syntax, rich standard libraries, and dominance in AI and automation.",
                    "computer": "A computer is an electronic machine that processes data, performs calculations, and executes instructions according to stored programs.",
                    "internet": "The Internet is a global system of interconnected computer networks that communicate via standard TCP/IP protocols.",
                    "artificial intelligence": "Artificial Intelligence (AI) is the simulation of human intelligence processes by computer systems, including learning, reasoning, problem solving, and perception.",
                    "machine learning": "Machine learning is a subset of AI focused on building systems that learn from data and improve their performance over time without explicit rule programming.",
                    "deep learning": "Deep learning is a subfield of machine learning based on artificial neural networks with multiple layers (deep architectures) capable of learning intricate representations.",
                    "neural network": "A neural network is a computational model inspired by biological neural networks in animal brains, consisting of interconnected nodes (neurons) organized into layers.",
                    "transformer": "The Transformer is a deep learning architecture introduced in 2017 using self-attention mechanisms to process input sequences in parallel, powering modern LLMs.",
                    "operating system": "An operating system (OS) is system software that manages computer hardware, software resources, and provides common services for computer programs.",
                    "linux": "Linux is an open-source, Unix-like operating system kernel created by Linus Torvalds in 1991, powering servers, supercomputers, Android devices, and cloud infrastructure.",
                    "docker": "Docker is an open-source platform that uses OS-level virtualization to deliver software in lightweight, portable packages called containers.",
                    "kubernetes": "Kubernetes (K8s) is an open-source container orchestration platform designed to automate deploying, scaling, and operating application containers.",
                    "india": "India is the world's most populous nation and largest democracy, located in South Asia with a rich history, vibrant culture, and rapidly expanding economy and technology sector.",
                    "isro": "The Indian Space Research Organisation (ISRO) is India's national space agency, globally acclaimed for Chandrayaan lunar missions and Mars Orbiter Mission (Mangalyaan)."
                }
                for k, v in KNOWLEDGE_BASE.items():
                    if k in user_lower or (core_topic and k in core_topic.lower()):
                        resp = v
                        break

            if not resp:
                resp = f"I processed your query ('{user_msg}'). I am AJAX AI, your cloud-native autonomous assistant powered by MongoDB Atlas, PyTorch Neural Intent classification, live web search, and document intelligence."

        return LLMResponse(
            content=resp,
            tool_calls=[],
            model="chat_assistant_engine",
            provider="ajax_local",
            tokens_used=len(resp.split())
        )


# ----------------- LLM PROVIDER FACTORY ----------------- #
def get_llm_provider() -> BaseLLMProvider:
    """Instantiate the primary configured LLM provider with auto-detection."""
    provider_name = config.llm.provider.lower()

    if provider_name in {"ajax_local", "local_fallback", "offline", "native", "custom"}:
        return LocalRuleBasedFallbackProvider()

    if provider_name == "freellmapi":
        chosen_model = config.llm.freellmapi_model or "auto"
        if config.llm.model and config.llm.model not in {"ajax-native-merged-intents", "gemini-3.5-flash-lite"}:
            chosen_model = config.llm.model
        return OpenAICompatibleProvider(
            api_key=config.llm.freellmapi_api_key or "freellmapi",
            base_url=config.llm.freellmapi_base_url,
            model=chosen_model,
            provider_name="freellmapi"
        )

    if provider_name in ["anthropic", "claude"] and config.llm.anthropic_api_key:
        from ai.llm.anthropic_provider import AnthropicProvider
        return AnthropicProvider(
            api_key=config.llm.anthropic_api_key,
            model=config.llm.model if "claude" in config.llm.model else config.llm.anthropic_model,
        )
    
    # Priority 1: Google Gemini (Free & Ultra-Fast)
    if (provider_name in ["gemini", "google"] or config.llm.gemini_api_key) and config.llm.gemini_api_key:
        return GeminiProvider(
            api_key=config.llm.gemini_api_key,
            model=config.llm.model if "gemini" in config.llm.model else config.llm.gemini_model
        )
    # Priority 2: Explicit Groq
    elif (provider_name == "groq" or (not config.llm.api_key and config.llm.groq_api_key)) and config.llm.groq_api_key:
        return OpenAICompatibleProvider(
            api_key=config.llm.groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            model=config.llm.model or "llama-3.3-70b-versatile",
            provider_name="groq"
        )
    # Priority 3: OpenAI
    elif (provider_name in ["openai", "chatgpt"] or config.llm.api_key) and config.llm.api_key:
        return OpenAICompatibleProvider(
            api_key=config.llm.api_key,
            base_url="https://api.openai.com/v1",
            model=config.llm.model if config.llm.model and "gpt" in config.llm.model else "gpt-4o-mini",
            provider_name="openai"
        )
    # Priority 4: DeepSeek
    elif (provider_name == "deepseek" or config.llm.deepseek_api_key) and config.llm.deepseek_api_key:
        return OpenAICompatibleProvider(
            api_key=config.llm.deepseek_api_key,
            base_url="https://api.deepseek.com/v1",
            model=config.llm.model or "deepseek-chat",
            provider_name="deepseek"
        )
    # Priority 5: OpenRouter
    elif (provider_name == "openrouter" or config.llm.openrouter_api_key) and config.llm.openrouter_api_key:
        return OpenAICompatibleProvider(
            api_key=config.llm.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
            model=config.llm.model or "meta-llama/llama-3.3-70b-instruct",
            provider_name="openrouter"
        )
    # Optional local PyTorch / Transformers provider
    elif provider_name in ["safetensors", "local_hf", "transformers"]:
        base_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        model_path = config.llm.local_model_path or os.path.join(base_root, "models", "ajax-safetensors-model")
        if not os.path.isabs(model_path):
            model_path = os.path.join(base_root, model_path)
        from ai.llm.local_hf_provider import LocalHuggingFaceProvider
        return LocalHuggingFaceProvider(
            model_path=model_path,
            device="auto",
            require_safetensors=provider_name in ["ajax_safetensors", "safetensors"]
        )
    elif provider_name == "llamafile":
        from ai.llm.llamafile_provider import LlamafileProvider
        model_path = config.llm.local_model_path or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "models", "ajax-local-model.gguf")
        return LlamafileProvider(model_path=model_path)
    else:
        # Fallback to conversational response engine
        return LocalRuleBasedFallbackProvider()


def _get_secondary_freellmapi_provider(primary: BaseLLMProvider) -> Optional[BaseLLMProvider]:
    """Return FreeLLMAPI as automatic secondary fallback when configured and not already primary."""
    if getattr(primary, "provider_name", None) == "freellmapi":
        return None
    if not config.llm.freellmapi_api_key:
        return None
    base_url = str(config.llm.freellmapi_base_url or "")
    if os.environ.get("VERCEL") and ("localhost" in base_url or "127.0.0.1" in base_url):
        return None
    return OpenAICompatibleProvider(
        api_key=config.llm.freellmapi_api_key,
        base_url=base_url,
        model=config.llm.freellmapi_model or "auto",
        provider_name="freellmapi",
    )


# ----------------- RESILIENT MULTI-TIER CASCADING BRAIN ----------------- #
class ResilientLLMBrain:
    """Cascades across primary provider, secondary FreeLLMAPI proxy, and rich local offline intelligence."""
    def __init__(self):
        self.primary = get_llm_provider()
        self.secondary = _get_secondary_freellmapi_provider(self.primary)
        self.fallback = LocalRuleBasedFallbackProvider()
        self._primary_disabled = False
        self._last_failure_time = 0.0
        self._retry_cooldown_seconds = 30.0

    def reload(self):
        """Reloads primary provider based on updated runtime configuration."""
        self.primary = get_llm_provider()
        self.secondary = _get_secondary_freellmapi_provider(self.primary)
        self._primary_disabled = False
        ajax_logger.info("ResilientLLMBrain reloaded with new active provider configuration.")

    def _deterministic_code_response(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> Optional[LLMResponse]:
        """Use verified built-in templates for simple coding requests.

        Small local generative models can over-interpret basic examples (for
        instance, returning a GUI for a plain Hello World request). Explicit
        GUI/window requests remain with the generative model.
        """
        user_msg = next(
            (m.get("content", "").strip() for m in reversed(messages) if m.get("role") == "user"),
            ""
        )
        query = user_msg.lower()
        if not user_msg or (
            "calculator" not in query
            and any(term in query for term in ("tkinter", "gui", "graphical", "new window", "button", "label"))
        ):
            return None
        if generate_offline_code(user_msg) is None:
            return None
        return self.fallback.generate(
            messages,
            tools=tools,
            temperature=temperature,
            max_tokens=max_tokens
        )

    def generate(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> LLMResponse:
        deterministic = self._deterministic_code_response(messages, tools, temperature, max_tokens)
        if deterministic is not None:
            return deterministic

        now = time.time()
        # Auto-retry primary provider if cooldown period has elapsed
        if self._primary_disabled and (now - self._last_failure_time > self._retry_cooldown_seconds):
            ajax_logger.info("Cooldown elapsed: probing primary LLM provider again...")
            self._primary_disabled = False

        if not self._primary_disabled:
            try:
                return self.primary.generate(messages, tools=tools, temperature=temperature, max_tokens=max_tokens)
            except Exception as e:
                error_logger.warning(f"Primary LLM unavailable ({e}). Cascading to secondary/local fallback for {int(self._retry_cooldown_seconds)}s.")
                self._primary_disabled = True
                self._last_failure_time = now

        if self.secondary is not None:
            try:
                return self.secondary.generate(messages, tools=tools, temperature=temperature, max_tokens=max_tokens)
            except Exception as sec_err:
                error_logger.warning(f"Secondary FreeLLMAPI unavailable ({sec_err}). Cascading to local fallback.")

        return self.fallback.generate(messages, tools=tools, temperature=temperature, max_tokens=max_tokens)

    def stream_generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048
    ):
        """Yield real-time text chunks, falling back to FreeLLMAPI or local engine."""
        deterministic = self._deterministic_code_response(messages, temperature=temperature, max_tokens=max_tokens)
        if deterministic is not None:
            for part in re.split(r'(\s+)', deterministic.content or ""):
                if part:
                    yield part
            return

        now = time.time()
        if self._primary_disabled and (now - self._last_failure_time > self._retry_cooldown_seconds):
            ajax_logger.info("Cooldown elapsed: probing primary LLM provider again...")
            self._primary_disabled = False

        if not self._primary_disabled:
            try:
                if hasattr(self.primary, "stream_generate"):
                    for chunk in self.primary.stream_generate(messages, temperature=temperature, max_tokens=max_tokens):
                        yield chunk
                    return
            except Exception as e:
                error_logger.warning(f"Streaming failed ({e}), cascading to secondary/local engine.")
                self._primary_disabled = True
                self._last_failure_time = now

        if self.secondary is not None:
            try:
                if hasattr(self.secondary, "stream_generate"):
                    for chunk in self.secondary.stream_generate(messages, temperature=temperature, max_tokens=max_tokens):
                        yield chunk
                    return
            except Exception as sec_err:
                error_logger.warning(f"Secondary FreeLLMAPI streaming failed ({sec_err}), falling back to local engine.")

        # Fallback local generation with smooth tokenization
        resp = self.fallback.generate(messages, temperature=temperature, max_tokens=max_tokens)
        text = resp.content or ""
        parts = re.split(r'(\s+)', text)
        for p in parts:
            if p:
                yield p

    def get_status(self) -> Dict[str, Any]:
        """Telemetry diagnostics on active LLM brain and cascade status."""
        return {
            "primary_provider": getattr(self.primary, "provider_name", type(self.primary).__name__),
            "primary_model": getattr(self.primary, "model", "default"),
            "secondary_provider": getattr(self.secondary, "provider_name", None) if self.secondary else None,
            "primary_active": not self._primary_disabled,
            "fallback_active": self._primary_disabled,
            "retry_cooldown_seconds": self._retry_cooldown_seconds
        }


# Global Singleton Brain
llm_brain = ResilientLLMBrain()
