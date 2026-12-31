{
  document.querySelector(".install-copy").addEventListener("click", async ({ currentTarget: button }) => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Copy failed";
    }
    setTimeout(() => (button.textContent = "Copy"), 1500);
  });

  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // The stage: recorded runs. The page holds them finished, a play hides them and shows them again.

  const stage = document.querySelector(".stage");
  const deck = stage.querySelector(".deck");
  const view = stage.querySelector(".deck-view");
  const people = { one: deck.querySelector(".one .bob"), two: deck.querySelector(".two .bob") };
  const events = JSON.parse(stage.querySelector(".demo-data").textContent);
  const SLOWER = 10; // The words of the stream would come faster than one can read
  let scene = "chat";
  let run = 0;

  const point = (lines) => {
    for (const line of stage.querySelectorAll(`#stage-${scene} .ln`)) {
      line.classList.toggle("on", lines.includes(line.dataset.n));
    }
  };
  const hop = (who) =>
    !still &&
    people[who]?.animate(
      { transform: ["none", "translateY(-14px)", "none", "translateY(-7px)", "none"] },
      { duration: 480, easing: "ease-out" },
    );

  const steps = (box) => {
    const parts = Array.from(box.querySelectorAll(".step"));
    for (const part of parts) part.classList.add("wait");
    return {
      end: Math.max(...parts.map((part) => +part.dataset.at)) + 600,
      draw(now) {
        for (const part of parts) {
          if (!part.classList.contains("wait") || +part.dataset.at > now) continue;
          part.classList.remove("wait");
          point(part.dataset.lines.split(" "));
          hop(part.dataset.who);
          view.scrollTo({ top: part.offsetTop + part.offsetHeight - view.clientHeight + 16, behavior: "smooth" });
        }
      },
    };
  };

  const words = (box) => {
    const made = box.querySelector(".made");
    const tail = document.createElement("span");
    tail.className = "tail";
    made.replaceChildren(tail);
    let next = 0;
    let hopped = 0;
    return {
      end: events.at(-1)[0] * SLOWER + 300,
      draw(now) {
        point(["10", "11"]);
        for (; next < events.length && events[next][0] * SLOWER <= now; next++) {
          tail.before(events[next][1]);
          tail.textContent = events[next][2];
          view.scrollTop = view.scrollHeight;
        }
        if (now - hopped > 900) {
          hopped = now;
          hop("two");
        }
      },
    };
  };

  const play = () => {
    const turn = ++run;
    const box = view.querySelector(`[data-scene="${scene}"]`);
    view.scrollTop = 0;
    const show = scene === "stream" ? words(box) : steps(box);
    if (still) {
      show.draw(Infinity);
      point([]);
      return;
    }
    const start = performance.now();
    deck.classList.add("playing");
    const frame = (time) => {
      if (turn !== run) return;
      show.draw(time - start);
      if (time - start < show.end) return requestAnimationFrame(frame);
      deck.classList.remove("playing");
      point([]);
    };
    requestAnimationFrame(frame);
  };

  stage.querySelector(".play").addEventListener("click", play);
  stage.addEventListener("tab", ({ detail }) => {
    scene = detail;
    stage.querySelector(".deck-state").textContent = stage.querySelector(`#stage-tab-${scene}`).dataset.state;
    for (const box of view.children) box.hidden = box.dataset.scene !== scene;
    play();
  });
  if (!still) {
    for (const part of view.querySelectorAll('[data-scene="chat"] .step')) part.classList.add("wait");
    new IntersectionObserver(
      ([entry], observer) => {
        if (!entry.isIntersecting) return;
        observer.disconnect();
        if (!run) play();
      },
      { threshold: 0.35 },
    ).observe(view);
  }

  // Point at a formatted word, and its translation lights up too
  const message = view.querySelector('[data-scene="telegram"]');
  const light = ({ target }) => {
    const key = target.closest?.("[data-k]")?.dataset.k;
    for (const part of message.querySelectorAll("[data-k]")) part.classList.toggle("same", part.dataset.k === key);
  };
  message.addEventListener("pointerover", light);
  message.addEventListener("pointerleave", light);
  message.addEventListener("click", ({ target }) => target.closest(".spoiler")?.classList.toggle("open"));

  // How long a text takes

  const race = document.querySelector(".race");
  const spoken = (seconds) =>
    seconds < 1
      ? `${(seconds * 1000).toFixed(0)} ms`
      : seconds < 10
        ? `${seconds.toFixed(1)} s`
        : seconds < 90
          ? `${seconds.toFixed(0)} s`
          : `${Math.floor(seconds / 60)} min ${Math.floor(seconds % 60)} s`;
  race.addEventListener("change", ({ target }) => {
    const words = +target.value;
    race.querySelector(".race-title b").textContent = `${words.toLocaleString("en")} words`;
    for (const row of race.querySelectorAll("li")) row.querySelector("b").textContent = spoken(words / row.dataset.speed);
  });
  race.classList.add("wait");
  new IntersectionObserver(
    ([entry], observer) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      race.classList.remove("wait");
    },
    { threshold: 0.4 },
  ).observe(race);

  // Languages: type two, or press them

  const editor = document.querySelector(".editor");
  const fields = Array.from(editor.querySelectorAll("input"));
  const about = editor.querySelector(".complete-doc");
  const [core, known] = JSON.parse(editor.querySelector("script").textContent);
  const buttons = Array.from(editor.querySelectorAll(".complete button"));
  let field = fields[1];
  const plain = (text) => text.trim().toLowerCase();
  const find = (text) => known.find(([code, name, native]) => [code, name, native].some((form) => plain(form) === plain(text)));
  const pick = () => {
    const pair = fields.map(({ value }) => find(value));
    const query = plain(field.value);
    const open = !find(field.value);
    let left = 0;
    buttons.forEach((button, i) => {
      const fits = !open || known[i].slice(0, 3).some((form) => plain(form).startsWith(query));
      button.parentElement.classList.toggle("on", pair.includes(known[i]));
      button.parentElement.hidden = !fits;
      left += fits;
    });
    for (const input of fields) input.style.width = `${Math.max(input.value.length, 2) + 0.5}ch`;
    if (pair[0] && pair[0] === pair[1]) {
      about.textContent = "Choose two different languages.";
    } else if (pair[0] && pair[1]) {
      const [[, from, , a], [, to, , b]] = pair;
      about.textContent = `${from} to ${to}, and back. aiomt download ${pair[0][0]} ${pair[1][0]} fetches ${Math.round(core + a + b)} MB, once. Every further language adds ${Math.round(a)} MB.`;
    } else {
      about.textContent = left ? "Keep typing, or press one." : "This language has no model yet.";
    }
  };
  for (const input of fields) {
    input.addEventListener("input", pick);
    input.addEventListener("focus", () => {
      field = input;
      input.select();
    });
  }
  for (const button of buttons) {
    button.addEventListener("click", () => {
      field.value = button.dataset.code;
      pick();
    });
  }
  pick();
}
