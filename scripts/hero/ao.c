// ambient occlusion per vertex by marching rays through the solid; near = sulcus darkening, far = large-scale shade
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
int main(int c,char**a){int N[3]={292,312,352};size_t S=(size_t)N[0]*N[1]*N[2];unsigned char*V=malloc(S);FILE*f=fopen("solid.bin","rb");if(fread(V,1,S,f)!=S)return 1;fclose(f);char p[64];sprintf(p,"%s.v",a[1]);f=fopen(p,"rb");fseek(f,0,2);int n=ftell(f)/12;rewind(f);float*P=malloc(n*12);if(fread(P,12,n,f)!=n)return 1;fclose(f);sprintf(p,"%s.f",a[1]);f=fopen(p,"rb");fseek(f,0,2);int t=ftell(f)/12;rewind(f);unsigned*I=malloc(t*12);if(fread(I,12,t,f)!=t)return 1;fclose(f);
 float*M=calloc(n,12);for(int k=0;k<t;k++){float*x=P+3*I[3*k],*y=P+3*I[3*k+1],*z=P+3*I[3*k+2],u[3],v[3],w[3];for(int q=0;q<3;q++){u[q]=y[q]-x[q];v[q]=z[q]-x[q];}w[0]=u[1]*v[2]-u[2]*v[1];w[1]=u[2]*v[0]-u[0]*v[2];w[2]=u[0]*v[1]-u[1]*v[0];for(int e=0;e<3;e++)for(int q=0;q<3;q++)M[3*I[3*k+e]+q]+=w[q];}
 double cx=0,s=0;for(int i=0;i<n;i++){float l=sqrtf(M[3*i]*M[3*i]+M[3*i+1]*M[3*i+1]+M[3*i+2]*M[3*i+2])+1e-20;for(int q=0;q<3;q++)M[3*i+q]/=l;s+=M[3*i]*P[3*i]+M[3*i+1]*(P[3*i+1]-.83)+M[3*i+2]*P[3*i+2];}float sg=s<0?-1:1;fprintf(stderr,"orientation %g\n",sg);
 float o[3]={-.073f,.752f,-.090f};unsigned char*A=malloc(n*2);float*B=malloc(n*12);
 #pragma omp parallel for
 for(int i=0;i<n;i++){float nn[3]={sg*M[3*i],sg*M[3*i+1],sg*M[3*i+2]},near=0,far=0,W=0;for(int r=0;r<96;r++){float u=(r+.5f)/96,ph=r*2.399963f,z=1-2*u,q=sqrtf(1-z*z),d[3]={q*cosf(ph),q*sinf(ph),z};float w=d[0]*nn[0]+d[1]*nn[1]+d[2]*nn[2];if(w<=.03)continue;W+=w;float g[3];for(int k=0;k<3;k++)g[k]=(P[3*i+k]+nn[k]*.0009f-o[k])/.0005f;float D=1;for(;D<120;D+=D<16?1:2){int x=g[0]+d[0]*D,y=g[1]+d[1]*D,zz=g[2]+d[2]*D;if(x<0||y<0||zz<0||x>=N[0]||y>=N[1]||zz>=N[2]){D=999;break;}if(V[((size_t)zz*N[1]+y)*N[0]+x])break;}near+=w*(D<20?D/20:1);far+=w*(D<120?D/160:1);}
  A[2*i]=255*fminf(1,near/W);A[2*i+1]=255*fminf(1,far/W);for(int k=0;k<3;k++)B[3*i+k]=nn[k];}
 sprintf(p,"%s.ao",a[1]);f=fopen(p,"wb");fwrite(A,2,n,f);fclose(f);sprintf(p,"%s.n",a[1]);f=fopen(p,"wb");fwrite(B,12,n,f);fclose(f);printf("%g\n",sg);}
