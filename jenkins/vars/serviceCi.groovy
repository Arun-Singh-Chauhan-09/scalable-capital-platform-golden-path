// Jenkins shared library step with the same stages as service-ci.yml, for teams
// that haven't moved to GitHub Actions yet. One definition, many Jenkinsfiles:
//
//   @Library('platform') _
//   serviceCi(serviceDir: 'services/orders-api', imageName: 'orders-api')
//
// Assumes agents labelled 'arm64 && docker' with node, docker and trivy installed.

def call(Map cfg = [:]) {
    String serviceDir = cfg.serviceDir ?: error('serviceCi: serviceDir is required')
    String imageName  = cfg.imageName  ?: error('serviceCi: imageName is required')
    String publishEnv = cfg.publishEnv ?: ''          // e.g. 'staging'; empty = no push
    String awsRegion  = cfg.awsRegion  ?: 'eu-central-1'
    String pushRole   = cfg.pushRole   ?: ''          // role that trusts the Jenkins agents' instance role

    pipeline {
        agent { label 'arm64 && docker' }
        options {
            timeout(time: 30, unit: 'MINUTES')
            disableConcurrentBuilds(abortPrevious: true)
            buildDiscarder(logRotator(numToKeepStr: '30'))   // build history costs disk too
            timestamps()
        }
        environment {
            IMAGE = "${imageName}:${env.GIT_COMMIT}"
        }
        stages {
            stage('Test') {
                steps {
                    dir(serviceDir) {
                        sh 'npm ci --ignore-scripts'
                        sh 'npm run lint'
                        sh 'npm test'
                        sh 'npm audit --omit=dev --audit-level=high'
                    }
                }
            }
            stage('Build image') {
                steps {
                    sh "docker build -t \"${IMAGE}\" ${serviceDir}"
                }
            }
            stage('Scan image') {
                steps {
                    sh "trivy image --severity CRITICAL --ignore-unfixed --exit-code 1 \"${IMAGE}\""
                    sh "trivy image --format cyclonedx --output sbom.cdx.json \"${IMAGE}\""
                    archiveArtifacts artifacts: 'sbom.cdx.json'
                }
            }
            stage('Publish') {
                when {
                    allOf {
                        branch 'main'
                        expression { publishEnv && pushRole }
                    }
                }
                steps {
                    // The agents' instance role assumes pushRole: no AWS keys stored in Jenkins.
                    withAWS(role: pushRole, region: awsRegion) {
                        sh """
                          REGISTRY=\$(aws sts get-caller-identity --query Account --output text).dkr.ecr.${awsRegion}.amazonaws.com
                          aws ecr get-login-password | docker login --username AWS --password-stdin "\$REGISTRY"
                          docker tag "${IMAGE}" "\$REGISTRY/${IMAGE}"
                          docker push "\$REGISTRY/${IMAGE}"
                        """
                    }
                }
            }
        }
        post {
            failure {
                // Same diagnosis as on GitHub: redacted, rules first, LLM only for unknowns.
                sh "curl -sf \"${env.BUILD_URL}consoleText\" -o failed.log || true"
                sh 'python3 -m tools.ci_doctor failed.log > ci-doctor.md || true'
                archiveArtifacts artifacts: 'ci-doctor.md', allowEmptyArchive: true
            }
            always {
                sh "docker image rm \"${IMAGE}\" || true"   // don't fill the agent's disk
            }
        }
    }
}
