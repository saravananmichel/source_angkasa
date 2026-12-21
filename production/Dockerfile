FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY production/api/Angkasa.Api.csproj production/api/
RUN dotnet restore production/api/Angkasa.Api.csproj
COPY production/api/ production/api/
RUN dotnet publish production/api/Angkasa.Api.csproj -c Release -o /out --no-restore
FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out/ .
COPY web/ wwwroot/
COPY production/ui/production.js wwwroot/
# Exclude browser-persisted demo data and the synthetic scanned form.
RUN sed -i '/^let records;try{/c\let records=[];' wwwroot/app.js && sed -i '/^const store=()/c\const store=()=>{};' wwwroot/app.js && ! grep -q 'localStorage' wwwroot/app.js
RUN rm -f wwwroot/sample-1.png && sed -i 's|<script src="app.js"></script>|<script src="app.js"></script><script src="production.js"></script>|' wwwroot/index.html
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet","Angkasa.Api.dll"]
