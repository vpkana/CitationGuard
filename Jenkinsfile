pipeline {
    agent any

    options {
        skipDefaultCheckout()
    }

    triggers {
        pollSCM('* * * * *')
    }

    stages {
        stage('Checkout Source Code') {
            steps {
                checkout scm
                echo 'Source code fetched successfully.'
            }
        }

        stage('Verify Source Code') {
            steps {
                script {
                    if (isUnix()) {
                        sh 'git log -1 --oneline'
                        sh 'ls -la'
                    } else {
                        bat 'git log -1 --oneline'
                        bat 'dir'
                    }
                }
            }
        }
    }

    post {
        success {
            echo 'Pipeline executed successfully!'
        }

        failure {
            echo 'Pipeline execution failed!'
        }
    }
}