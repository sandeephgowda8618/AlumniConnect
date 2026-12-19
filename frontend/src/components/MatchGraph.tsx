const SKILLS = [
  { label: 'Python', y: 84 },
  { label: 'Machine Learning', y: 176 },
  { label: 'SQL', y: 268 },
];
const MENTORS = [
  { name: 'Rohit', job: 'ML engineer', y: 62, links: [0, 1], best: true },
  { name: 'Ananya', job: 'Data engineer', y: 176, links: [0, 2] },
  { name: 'Arjun', job: 'Backend engineer', y: 290, links: [2] },
];

/** How matching works: the student reaches mentors through the skills they share. */
export default function MatchGraph() {
  return (
    <svg viewBox="0 0 560 352" className="w-full" role="img"
      aria-label="A student connected through Python, Machine Learning and SQL to three mentors. Rohit shares the most and is the best match.">
      <g fill="none" strokeWidth="2">
        {SKILLS.map((skill, i) => (
          <path key={skill.label} d={`M72 176 C130 176 130 ${skill.y} 190 ${skill.y}`} stroke={i < 2 ? '#f0b13a' : '#2c8a70'} strokeWidth={i < 2 ? 3 : 2} />
        ))}
        {MENTORS.flatMap((mentor) => mentor.links.map((link) => (
          <path key={mentor.name + link} d={`M330 ${SKILLS[link].y} C380 ${SKILLS[link].y} 372 ${mentor.y} 418 ${mentor.y}`}
            stroke={mentor.best ? '#f0b13a' : '#2c8a70'} strokeWidth={mentor.best ? 3 : 2} />
        )))}
      </g>

      <circle cx="46" cy="176" r="32" fill="#dcebe5" />
      <g fill="#0b3b31">
        <circle cx="46" cy="168" r="9" />
        <path d="M28 196c0-11 8-17 18-17s18 6 18 17z" />
      </g>
      <text x="46" y="230" textAnchor="middle" fill="#fff" fontSize="16" fontWeight="700">You</text>

      {SKILLS.map((skill) => (
        <g key={skill.label}>
          <rect x="186" y={skill.y - 20} width="148" height="40" rx="20" fill="#0d4a3c" stroke="#8dbcab" />
          <text x="260" y={skill.y + 5} textAnchor="middle" fill="#fff" fontSize="15" fontWeight="600">{skill.label}</text>
        </g>
      ))}

      {MENTORS.map((mentor) => (
        <g key={mentor.name}>
          <circle cx="442" cy={mentor.y} r="26" fill={mentor.best ? '#f0b13a' : '#b9d7cc'} />
          <g fill="#0b3b31">
            <circle cx="442" cy={mentor.y - 6} r="7.5" />
            <path d={`M427 ${mentor.y + 16}c0-9 6.500-13.500 15-13.500s15 4.500 15 13.500z`} />
          </g>
          <text x="478" y={mentor.y - 2} fill="#fff" fontSize="16" fontWeight="700">{mentor.name}</text>
          <text x="478" y={mentor.y + 17} fill="#b9d7cc" fontSize="13">{mentor.best ? 'Best match' : mentor.job.split(' ')[0]}</text>
        </g>
      ))}
    </svg>
  );
}
