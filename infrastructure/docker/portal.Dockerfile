FROM project-research:integrated
USER root
COPY frontend /app/frontend
COPY research/dashboard /app/research/dashboard
RUN chown -R appuser /app/frontend /app/research
USER appuser
WORKDIR /app
CMD ["streamlit", "run", "frontend/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
