/* VocabLift 前端交互脚本 */

document.addEventListener("DOMContentLoaded", function () {
    // ── 搜索防抖 ──
    let searchTimer = null;
    document.querySelectorAll("[data-search]").forEach((el) => {
        el.addEventListener("input", function () {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(() => loadBrowsePage(1), 300);
        });
    });

    // ── 层级筛选 ──
    document.querySelectorAll("[data-tier-filter]").forEach((el) => {
        el.addEventListener("change", function () {
            loadBrowsePage(1);
        });
    });

    // ── 分页 ──
    document.querySelectorAll("[data-pagination]").forEach((el) => {
        el.addEventListener("click", function () {
            const page = parseInt(this.dataset.page);
            if (!isNaN(page)) loadBrowsePage(page);
        });
    });

    // ── 闪卡交互 ──
    initFlashcard();

    // ── 复习交互 ──
    initReview();

    // ── 测验交互 ──
    initQuiz();

    // ── 阅读生成 ──
    initReading();
});

/* ═══════════ 词表浏览 ═══════════ */
function loadBrowsePage(page) {
    const container = document.getElementById("browse-container");
    if (!container) return;

    const search = document.querySelector("[data-search]")?.value || "";
    const tier = document.querySelector("[data-tier-filter]")?.value || "";
    const perPage = 50;

    container.innerHTML = '<div class="text-center text-muted" style="padding:40px">加载中…</div>';

    fetch(`/browse/data?page=${page}&per_page=${perPage}&tier=${tier}&search=${encodeURIComponent(search)}`)
        .then((r) => r.json())
        .then((data) => {
            if (data.words.length === 0) {
                container.innerHTML = '<div class="empty-state"><div class="icon">🔍</div><p>未找到匹配的单词</p></div>';
                return;
            }
            let html = '<table class="data-table"><thead><tr><th>#</th><th>单词</th><th>音标</th><th>释义</th><th>层级</th><th>状态</th></tr></thead><tbody>';
            data.words.forEach((w) => {
                const tierBadge = `<span class="badge badge-${w.status || 'new'}">${w.tier || ''}</span>`;
                const statusBadge = getStatusBadge(w.status || 'new');
                html += `<tr onclick="window.location='/word/${w.id}'" style="cursor:pointer">
                    <td>${w.rank}</td>
                    <td class="word-cell">${w.word}</td>
                    <td class="text-muted">${w.phonetic || ''}</td>
                    <td>${(w.meaning || '').slice(0, 50)}</td>
                    <td>${tierBadge}</td>
                    <td>${statusBadge}</td>
                </tr>`;
            });
            html += "</tbody></table>";

            // 分页
            html += '<div class="pagination">';
            if (page > 1) html += `<button class="page-btn" onclick="loadBrowsePage(${page - 1})">‹</button>`;
            for (let p = Math.max(1, page - 3); p <= Math.min(data.pages, page + 3); p++) {
                html += `<button class="page-btn ${p === page ? 'active' : ''}" onclick="loadBrowsePage(${p})">${p}</button>`;
            }
            if (page < data.pages) html += `<button class="page-btn" onclick="loadBrowsePage(${page + 1})">›</button>`;
            html += `</div>`;

            container.innerHTML = html;
        })
        .catch(() => {
            container.innerHTML = '<div class="empty-state"><div class="icon">❌</div><p>加载失败</p></div>';
        });
}

function getStatusBadge(status) {
    const map = { new: "未学", learning: "学习中", review: "复习中", mastered: "已掌握" };
    const cls = { new: "badge-new", learning: "badge-learning", review: "badge-review", mastered: "badge-mastered" };
    return `<span class="badge ${cls[status] || 'badge-new'}">${map[status] || status}</span>`;
}

/* ═══════════ 闪卡 ═══════════ */
function initFlashcard() {
    const section = document.getElementById("flashcard-section");
    if (!section) return;

    let currentCard = null;
    const cardEl = document.getElementById("flashcard");
    const frontEl = document.getElementById("fc-front");
    const backEl = document.getElementById("fc-back");
    const tierSelect = document.getElementById("fc-tier");
    const ratingGroup = document.getElementById("fc-ratings");
    const prevBtn = document.getElementById("fc-prev");
    const nextBtn = document.getElementById("fc-next");
    const doneMessage = document.getElementById("fc-done");

    function loadCard() {
        const tier = tierSelect ? tierSelect.value : "T1";
        fetch(`/learn/card?tier=${tier}`)
            .then((r) => r.json())
            .then((data) => {
                if (data.done) {
                    section.innerHTML = `<div class="empty-state"><div class="icon">🎉</div><p>${data.message}</p></div>`;
                    return;
                }
                currentCard = data;
                frontEl.innerHTML = `<div class="flashcard-word">${data.word}</div><div class="flashcard-phonetic">${data.phonetic || ''}</div><div class="flashcard-tip">点击翻转 / 按 Space</div>`;
                
                let exHtml = '';
                if (data.examples && data.examples.length > 0) {
                    exHtml = '<div style="margin-top:12px;border-top:1px solid #e2e8f0;padding-top:12px;width:100%">';
                    data.examples.forEach((ex) => {
                        exHtml += `<div class="flashcard-example">${ex}</div>`;
                    });
                    exHtml += '</div>';
                }
                backEl.innerHTML = `<div class="flashcard-meaning">${data.meaning || ''}</div>${exHtml}`;

                cardEl.querySelector(".flashcard-inner").classList.remove("flipped");
                ratingGroup.style.display = "none";
                doneMessage.style.display = "none";
            });
    }

    if (!cardEl) return;

    cardEl.addEventListener("click", function (e) {
        if (e.target.closest(".btn")) return;
        this.querySelector(".flashcard-inner").classList.toggle("flipped");
        ratingGroup.style.display = "flex";
    });

    document.addEventListener("keydown", function (e) {
        if (e.key === " " && cardEl) {
            e.preventDefault();
            cardEl.querySelector(".flashcard-inner").classList.toggle("flipped");
            ratingGroup.style.display = "flex";
        }
    });

    ratingGroup?.addEventListener("click", function (e) {
        const btn = e.target.closest("[data-quality]");
        if (!btn || !currentCard) return;
        const quality = parseInt(btn.dataset.quality);
        fetch("/learn/rate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ word_id: currentCard.id, quality: quality }),
        }).then(() => loadCard());
    });

    if (tierSelect) tierSelect.addEventListener("change", loadCard);

    if (prevBtn) prevBtn.style.display = "none";
    if (nextBtn) nextBtn.addEventListener("click", loadCard);

    loadCard();
}

/* ═══════════ 复习 ═══════════ */
function initReview() {
    const section = document.getElementById("review-section");
    if (!section) return;

    let currentCard = null;
    const cardEl = document.getElementById("review-card");
    const frontEl = document.getElementById("rv-front");
    const backEl = document.getElementById("rv-back");
    const ratingGroup = document.getElementById("rv-ratings");
    const progressEl = document.getElementById("rv-progress");
    const doneEl = document.getElementById("rv-done");
    const skipBtn = document.getElementById("rv-skip");

    function loadCard() {
        fetch("/review/card")
            .then((r) => r.json())
            .then((data) => {
                if (data.done) {
                    section.innerHTML = `<div class="empty-state"><div class="icon">🎉</div><p>${data.message}</p></div>`;
                    return;
                }
                currentCard = data;
                frontEl.innerHTML = `<div class="flashcard-word">${data.word}</div><div class="flashcard-phonetic">${data.phonetic || ''}</div><div class="flashcard-tip">点击翻转 / 按 Space</div>`;
                
                let exHtml = '';
                if (data.examples && data.examples.length > 0) {
                    exHtml = '<div style="margin-top:12px;border-top:1px solid #e2e8f0;padding-top:12px;width:100%">';
                    data.examples.forEach((ex) => {
                        exHtml += `<div class="flashcard-example">${ex}</div>`;
                    });
                    exHtml += '</div>';
                }
                backEl.innerHTML = `<div class="flashcard-meaning">${data.meaning || ''}</div>${exHtml}`;

                cardEl.querySelector(".flashcard-inner").classList.remove("flipped");
                ratingGroup.style.display = "none";

                if (progressEl && data.total_due) {
                    progressEl.innerHTML = `复习进度: ${data.done_cnt} / ${data.total_due}`;
                }
            });
    }

    if (!cardEl) return;

    cardEl.addEventListener("click", function () {
        this.querySelector(".flashcard-inner").classList.toggle("flipped");
        ratingGroup.style.display = "flex";
    });

    document.addEventListener("keydown", function (e) {
        if (e.key === " " && cardEl && document.getElementById("review-section")) {
            e.preventDefault();
            cardEl.querySelector(".flashcard-inner").classList.toggle("flipped");
            ratingGroup.style.display = "flex";
        }
    });

    ratingGroup?.addEventListener("click", function (e) {
        const btn = e.target.closest("[data-quality]");
        if (!btn || !currentCard) return;
        const quality = parseInt(btn.dataset.quality);
        fetch("/review/rate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ word_id: currentCard.id, quality: quality }),
        }).then(() => loadCard());
    });

    if (skipBtn) skipBtn.addEventListener("click", loadCard);

    loadCard();
}

/* ═══════════ 测验 ═══════════ */
function initQuiz() {
    const section = document.getElementById("quiz-section");
    if (!section) return;

    const startBtn = document.getElementById("quiz-start");
    const area = document.getElementById("quiz-area");

    if (startBtn) {
        startBtn.addEventListener("click", startQuiz);
    }

    function startQuiz() {
        if (startBtn) startBtn.style.display = "none";
        area.innerHTML = '<div class="text-center text-muted" style="padding:40px">生成题目中…</div>';

        fetch("/quiz/new")
            .then((r) => r.json())
            .then((data) => {
                if (!data.questions || data.questions.length === 0) {
                    area.innerHTML = '<div class="empty-state"><div class="icon">📝</div><p>暂时没有待测词汇。先通过闪卡学习掌握更多单词吧！</p></div>';
                    if (startBtn) startBtn.style.display = "block";
                    return;
                }
                renderQuiz(data.questions);
            });
    }

    function renderQuiz(questions) {
        let currentIndex = 0;
        let correctCount = 0;
        let answered = false;

        function showQuestion() {
            answered = false;
            const q = questions[currentIndex];
            const html = `
                <div class="flex-between mb-8">
                    <span>第 ${currentIndex + 1}/${questions.length} 题</span>
                    <span>正确: ${correctCount} | 剩余: ${questions.length - currentIndex - 1}</span>
                </div>
                <div class="progress-bar mb-16">
                    <div class="progress-fill" style="width:${((currentIndex) / questions.length) * 100}%"></div>
                </div>
                <div class="quiz-question">
                    <div class="quiz-context">${q.context}</div>
                    <div class="quiz-translation">${q.translation || ''}</div>
                    <div class="quiz-options" id="quiz-options">
                        ${q.options.map((opt, i) => `<button class="quiz-option" data-opt="${i}" data-word="${opt}">${opt}</button>`).join('')}
                    </div>
                </div>
            `;
            area.innerHTML = html;

            document.querySelectorAll(".quiz-option").forEach((btn) => {
                btn.addEventListener("click", function () {
                    if (answered) return;
                    answered = true;
                    const selected = this.dataset.word;
                    const correct = selected === q.correct_answer;
                    if (correct) correctCount++;

                    document.querySelectorAll(".quiz-option").forEach((b) => {
                        b.disabled = true;
                        if (b.dataset.word === q.correct_answer) b.classList.add("correct");
                        else if (b.dataset.word === selected && !correct) b.classList.add("wrong");
                    });

                    // 提交结果
                    fetch("/quiz/answer", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ 
                            word_id: q.word_id, 
                            sentence_index: q.sentence_index, 
                            is_correct: correct 
                        }),
                    }).then((r) => r.json()).then((res) => {
                        const note = document.createElement("div");
                        note.className = "text-center mt-16";
                        note.style.fontSize = "0.9rem";
                        if (res.word_verified) {
                            note.innerHTML = `✅ 正确！这个词已通过验证！<span style="font-size:1.2rem">🎉</span>`;
                        } else {
                            note.innerHTML = correct ? `✅ 正确！` : `❌ 答案是: <strong>${q.correct_answer}</strong>`;
                        }
                        area.appendChild(note);

                        // 自动进入下一题
                        setTimeout(() => {
                            currentIndex++;
                            if (currentIndex < questions.length) {
                                showQuestion();
                            } else {
                                showResult();
                            }
                        }, correct ? 600 : 1200);
                    });
                });
            });
        }

        function showResult() {
            const pct = Math.round((correctCount / questions.length) * 100);
            area.innerHTML = `
                <div class="empty-state">
                    <div class="icon">${pct >= 80 ? '🏆' : pct >= 50 ? '👍' : '💪'}</div>
                    <h2 style="font-size:1.5rem;margin-bottom:8px">测验完成!</h2>
                    <p style="font-size:1.1rem">${correctCount} / ${questions.length} (${pct}%)</p>
                    <p class="text-muted" style="margin-top:8px">${pct >= 80 ? '太棒了！' : pct >= 50 ? '继续加油！' : '多复习几遍再来！'}</p>
                    <div class="btn-group" style="justify-content:center;margin-top:20px">
                        <button class="btn btn-primary" onclick="document.getElementById('quiz-start')?.click()">再来一轮</button>
                        <a href="/" class="btn btn-outline">回首页</a>
                    </div>
                </div>
            `;
        }

        showQuestion();
    }
}

/* ═══════════ 阅读理解 ═══════════ */
function initReading() {
    const section = document.getElementById("reading-section");
    if (!section) return;

    const generateBtn = document.getElementById("reading-generate");
    const contentArea = document.getElementById("reading-content");

    if (generateBtn) {
        generateBtn.addEventListener("click", generateReading);
        generateReading(); // 自动加载第一篇
    }

    function generateReading() {
        contentArea.innerHTML = '<div class="text-center text-muted" style="padding:40px">生成文章中…</div>';

        fetch("/reading/generate", { method: "POST" })
            .then((r) => r.json())
            .then((data) => {
                if (data.error) {
                    contentArea.innerHTML = `<div class="empty-state"><div class="icon">📖</div><p>${data.error}</p></div>`;
                    return;
                }
                contentArea.innerHTML = `
                    <div class="reading-paper">
                        <h2>${data.title}</h2>
                        <p>${data.content}</p>
                        ${data.translation ? `<hr style="margin:20px 0;border:none;border-top:1px solid #ddd">
                        <p style="color:#666;font-size:0.95rem">${data.translation}</p>` : ''}
                    </div>
                    <div style="margin-top:12px;text-align:center;color:var(--text-muted);font-size:0.85rem">
                        字数: ${data.word_count} | 包含 ${data.focus_words.length} 个重点词
                    </div>
                    <div class="reading-word-list">
                        ${data.focus_words.map(w => `<span class="reading-word-tag">${w}</span>`).join('')}
                    </div>
                    <div class="text-center mt-16">
                        <button class="btn btn-outline" onclick="document.getElementById('reading-generate')?.click()">🔄 换一篇</button>
                    </div>
                `;
            })
            .catch(() => {
                contentArea.innerHTML = '<div class="empty-state"><div class="icon">❌</div><p>生成失败，请先掌握一些单词</p></div>';
            });
    }
}
