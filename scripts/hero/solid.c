// parts.bin -> occupancy of the whole brain at 0.5 mm, outside air removed, saved as uint8 volume
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define H 0.0005f
static int cmp(const void*a,const void*b){float x=*(float*)a,y=*(float*)b;return (x>y)-(x<y);}
int main(){FILE*f=fopen("parts.bin","rb");float o[3]={-.073f,.752f,-.090f};int N[3]={292,312,352};size_t S=(size_t)N[0]*N[1]*N[2];unsigned char*V=calloc(S,1);unsigned h[2];
 int cols=N[0]*N[1];float**L=calloc(cols,sizeof(float*));int*n=calloc(cols,4),*c=calloc(cols,4);int parts=0;long odd=0;
 while(fread(h,4,2,f)==2){float*P=malloc(h[0]*12);unsigned*I=malloc(h[1]*12);fread(P,12,h[0],f);fread(I,12,h[1],f);memset(n,0,cols*4);
  for(unsigned t=0;t<h[1];t++){float*a=P+3*I[3*t],*b=P+3*I[3*t+1],*d=P+3*I[3*t+2];float ax=(a[0]-o[0])/H,ay=(a[1]-o[1])/H,bx=(b[0]-o[0])/H,by=(b[1]-o[1])/H,dx=(d[0]-o[0])/H,dy=(d[1]-o[1])/H;double D=(double)(bx-ax)*(dy-ay)-(double)(dx-ax)*(by-ay);if(fabs(D)<1e-9)continue;
   int x0=floorf(fminf(ax,fminf(bx,dx))),x1=ceilf(fmaxf(ax,fmaxf(bx,dx))),y0=floorf(fminf(ay,fminf(by,dy))),y1=ceilf(fmaxf(ay,fmaxf(by,dy)));if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=N[0])x1=N[0]-1;if(y1>=N[1])y1=N[1]-1;
   for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){double px=x+.50013,py=y+.50027,u=((px-ax)*(dy-ay)-(dx-ax)*(py-ay))/D,v=((bx-ax)*(py-ay)-(px-ax)*(by-ay))/D;if(u<0||v<0||u+v>=1)continue;float z=(a[2]+u*(b[2]-a[2])+v*(d[2]-a[2])-o[2])/H;int k=y*N[0]+x;if(n[k]==c[k]){c[k]=c[k]?c[k]*2:4;L[k]=realloc(L[k],c[k]*4);}L[k][n[k]++]=z;}}
  for(int k=0;k<cols;k++)if(n[k]>1){if(n[k]&1)odd++;qsort(L[k],n[k],4,cmp);for(int i=0;i+1<n[k];i+=2){int z0=ceilf(L[k][i]-.5f),z1=floorf(L[k][i+1]-.5f);if(n[k]&1&&z1-z0>60)continue;if(z0<0)z0=0;if(z1>=N[2])z1=N[2]-1;for(int z=z0;z<=z1;z++)V[(size_t)z*cols+k]=1;}}
  free(P);free(I);parts++;}
 // close hairline gaps between neighbouring parts: dilate then erode by one voxel
 unsigned char*T=malloc(S);int st[3]={1,N[0],cols};for(int pass=0;pass<2;pass++){memcpy(T,V,S);for(int z=1;z<N[2]-1;z++)for(int y=1;y<N[1]-1;y++)for(int x=1;x<N[0]-1;x++){size_t i=(size_t)z*cols+y*N[0]+x;if(T[i]==(pass?1:0))for(int a=0;a<3;a++)if(T[i+st[a]]!=T[i]||T[i-st[a]]!=T[i]){V[i]=pass?0:1;break;}}}
 // outside air by flood fill; everything else is brain
 int*Q=malloc(S*sizeof(int));size_t q0=0,q1=0;memset(T,0,S);Q[q1++]=0;T[0]=1;while(q0<q1){size_t i=Q[q0++];int z=i/cols,y=(i%cols)/N[0],x=i%N[0];int nb[6][3]={{x+1,y,z},{x-1,y,z},{x,y+1,z},{x,y-1,z},{x,y,z+1},{x,y,z-1}};for(int a=0;a<6;a++){int*p=nb[a];if(p[0]<0||p[1]<0||p[2]<0||p[0]>=N[0]||p[1]>=N[1]||p[2]>=N[2])continue;size_t j=(size_t)p[2]*cols+p[1]*N[0]+p[0];if(!T[j]&&!V[j]){T[j]=1;Q[q1++]=j;}}}
 size_t in=0;for(size_t i=0;i<S;i++){V[i]=!T[i];in+=V[i];}f=fopen("vol.bin","wb");fwrite(V,1,S,f);fclose(f);printf("%d parts, %ld odd columns, volume %.0f ml\n",parts,odd,in*H*H*H*1e6);}
