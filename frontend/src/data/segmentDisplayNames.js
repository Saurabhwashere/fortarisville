export const DISPLAY_NAMES = {
  // Individual Contributor
  'ic_pragmatist':       { name: 'The Pragmatist IC',          role: 'Individual Contributor', tags: ['evidence-driven', 'practical', 'clear rationale'],    group: 'ic' },
  'ic_skeptic':          { name: 'The Skeptic IC',             role: 'Individual Contributor', tags: ['cautious', 'asks hard questions', 'been burned before'], group: 'ic' },
  'ic_advocate':         { name: 'The Advocate IC',            role: 'Individual Contributor', tags: ['optimistic', 'early adopter', 'trusts leadership'],     group: 'ic' },
  'ic_loyalist':         { name: 'The Loyalist IC',            role: 'Individual Contributor', tags: ['trusting', 'stabilising', 'long tenure'],               group: 'ic' },
  'ic_burnout_risk':     { name: 'The Burnout-Risk IC',        role: 'Individual Contributor', tags: ['exhausted', 'overloaded', 'low change capacity'],       group: 'ic' },

  // Senior Lead IC
  'senior_ic_pragmatist':  { name: 'The Pragmatist Senior IC',  role: 'Senior Lead IC', tags: ['influential', 'credible', 'calls things accurately'],    group: 'senior_ic' },
  'senior_ic_skeptic':     { name: 'The Skeptic Senior IC',     role: 'Senior Lead IC', tags: ['institutional memory', 'evidence-based', 'rigorous'],     group: 'senior_ic' },
  'senior_ic_advocate':    { name: 'The Advocate Senior IC',    role: 'Senior Lead IC', tags: ['champion', 'credible optimist', 'research-backed'],       group: 'senior_ic' },
  'senior_ic_loyalist':    { name: 'The Loyalist Senior IC',    role: 'Senior Lead IC', tags: ['constructive', 'trusted voice', 'paths forward'],         group: 'senior_ic' },
  'senior_ic_burnout_risk':{ name: 'The Burnout-Risk Senior IC',role: 'Senior Lead IC', tags: ['depleted', 'honest about capacity', 'crunch mode'],       group: 'senior_ic' },

  // Manager
  'manager_pragmatist':    { name: 'The Pragmatist Manager',    role: 'Manager', tags: ['team-focused', 'execution lens', 'implementation questions'],  group: 'manager' },
  'manager_skeptic':       { name: 'The Skeptic Manager',       role: 'Manager', tags: ['protective', 'names what he sees', 'channel for concerns'],    group: 'manager' },
  'manager_advocate':      { name: 'The Advocate Manager',      role: 'Manager', tags: ['energised by change', 'translator', 'constructive partner'],   group: 'manager' },
  'manager_loyalist':      { name: 'The Loyalist Manager',      role: 'Manager', tags: ['trusted', 'team care', 'conversation not resistance'],         group: 'manager' },
  'manager_burnout_risk':  { name: 'The Burnout-Risk Manager',  role: 'Manager', tags: ['stretched thin', 'surfaces costs', 'operational reality'],     group: 'manager' },

  // Senior Manager / Director
  'director_pragmatist':   { name: 'The Pragmatist Director',   role: 'Senior Manager Director', tags: ['systems thinker', 'second-order effects', 'wide scope'],   group: 'director' },
  'director_skeptic':      { name: 'The Skeptic Director',      role: 'Senior Manager Director', tags: ['long memory', 'requires rigor', 'can say unpopular things'], group: 'director' },
  'director_advocate':     { name: 'The Advocate Director',     role: 'Senior Manager Director', tags: ['builds momentum', 'constructive optimist', 'change expert'],group: 'director' },
  'director_loyalist':     { name: 'The Loyalist Director',     role: 'Senior Manager Director', tags: ['deep context', 'measured', 'institutional knowledge'],       group: 'director' },
  'director_burnout_risk': { name: 'The Burnout-Risk Director', role: 'Senior Manager Director', tags: ['firefighting mode', 'makes costs visible', 'depleted'],       group: 'director' },

  // Executive
  'exec_pragmatist':       { name: 'The Pragmatist Executive',  role: 'Executive', tags: ['COO lens', 'theory of change', 'implementation path'],       group: 'exec' },
  'exec_skeptic':          { name: 'The Skeptic Executive',     role: 'Executive', tags: ['cross-org experience', 'asks hard questions', 'reversibility'], group: 'exec' },
  'exec_advocate':         { name: 'The Advocate Executive',    role: 'Executive', tags: ['mandate for change', 'visible champion', 'conviction + pragmatism'], group: 'exec' },
  'exec_loyalist':         { name: 'The Loyalist Executive',    role: 'Executive', tags: ['CEO trust', 'stabilising voice', 'trust & execute'],          group: 'exec' },
  'exec_burnout_risk':     { name: 'The Burnout-Risk Executive',role: 'Executive', tags: ['depleted leadership', 'honest on capacity', 'high performer'], group: 'exec' },
}

export const SEGMENT_GROUPS = [
  { label: 'Individual Contributor', ids: ['ic_pragmatist', 'ic_skeptic', 'ic_advocate', 'ic_loyalist', 'ic_burnout_risk'] },
  { label: 'Senior Lead IC',         ids: ['senior_ic_pragmatist', 'senior_ic_skeptic', 'senior_ic_advocate', 'senior_ic_loyalist', 'senior_ic_burnout_risk'] },
  { label: 'Manager',                ids: ['manager_pragmatist', 'manager_skeptic', 'manager_advocate', 'manager_loyalist', 'manager_burnout_risk'] },
  { label: 'Senior Manager / Director', ids: ['director_pragmatist', 'director_skeptic', 'director_advocate', 'director_loyalist', 'director_burnout_risk'] },
  { label: 'Executive',              ids: ['exec_pragmatist', 'exec_skeptic', 'exec_advocate', 'exec_loyalist', 'exec_burnout_risk'] },
]
