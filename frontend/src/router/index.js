import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import DecisionTestView from '../views/DecisionTestView.vue'
import ProjectView from '../views/ProjectView.vue'
import SimulationView from '../views/SimulationView.vue'
import ReportView from '../views/ReportView.vue'
import WizardView from '../views/WizardView.vue'
import CompareView from '../views/CompareView.vue'
import QuickTestView from '../views/QuickTestView.vue'
import CascadeView from '../views/CascadeView.vue'

const routes = [
  {
    path: '/',
    name: 'home',
    component: HomeView,
  },
  {
    path: '/quick-test',
    name: 'quicktest',
    component: QuickTestView,
  },
  {
    path: '/cascade',
    name: 'cascade',
    component: CascadeView,
  },
  {
    path: '/decision-test',
    name: 'decision-test',
    component: DecisionTestView,
  },
  {
    path: '/wizard',
    name: 'wizard',
    component: WizardView,
  },
  {
    path: '/compare',
    name: 'compare',
    component: CompareView,
  },
  {
    path: '/project/:id',
    name: 'project',
    component: ProjectView,
    props: true,
  },
  {
    path: '/project/:projectId/simulation/:simulationId',
    name: 'simulation',
    component: SimulationView,
    props: true,
  },
  {
    path: '/project/:projectId/simulation/:simulationId/report',
    name: 'report',
    component: ReportView,
    props: true,
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
