import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import SocialView from '../views/SocialView.vue'
import ProjectView from '../views/ProjectView.vue'
import SimulationView from '../views/SimulationView.vue'
import ReportView from '../views/ReportView.vue'
import WizardView from '../views/WizardView.vue'
import CompareView from '../views/CompareView.vue'
import QuickScanView from '../views/QuickScanView.vue'
import CascadeView from '../views/CascadeView.vue'
import ValidationView from '../views/ValidationView.vue'

const routes = [
  {
    path: '/',
    name: 'home',
    component: HomeView,
  },
  {
    path: '/quick-scan',
    name: 'quickscan',
    component: QuickScanView,
  },
  {
    path: '/cascade',
    name: 'cascade',
    component: CascadeView,
  },
  {
    path: '/validate',
    name: 'validate',
    component: ValidationView,
  },
  {
    path: '/social',
    name: 'social',
    component: SocialView,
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
