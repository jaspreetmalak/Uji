// Grid A* core for the drone-mini router.
// 3D grid: L layers x H rows x W cols. 8-neighbour moves in-layer, vias between
// any two routing layers at cells where via_ok is set.
// cost[l][y][x] : float cost to enter cell (<0 => blocked)
// via_ok[y][x]  : 1 if a through via may be placed with centre here
// src[l][y][x]  : 1 for start cells; dst[l][y][x] : 1 for goal cells
// Output: path written into out (as packed indices), returns length or -1.
#include <stdlib.h>
#include <math.h>
#include <string.h>

typedef struct { float f; int idx; } node;

static node *heap; static int hn, hcap;
static void hpush(float f, int idx){
    if(hn>=hcap){ hcap = hcap? hcap*2 : 1<<16; heap = realloc(heap, sizeof(node)*hcap); }
    int i = hn++;
    while(i>0){ int p=(i-1)/2; if(heap[p].f<=f) break; heap[i]=heap[p]; i=p; }
    heap[i].f=f; heap[i].idx=idx;
}
static node hpop(void){
    node top=heap[0]; node last=heap[--hn]; int i=0;
    while(1){ int c=2*i+1; if(c>=hn) break; if(c+1<hn && heap[c+1].f<heap[c].f) c++;
        if(heap[c].f>=last.f) break; heap[i]=heap[c]; i=c; }
    heap[i]=last; return top;
}

int astar(int L, int H, int W, const float *cost, const float *via_map,
          const unsigned char *src, const unsigned char *dst,
          float via_cost, float bend_cost, int *out, int maxout,
          int tx0, int ty0, int tx1, int ty1)
{
    // tx0..tx1, ty0..ty1 : bounding box of goal cells for heuristic
    long N = (long)L*H*W;
    float *g = malloc(sizeof(float)*N);
    int *par = malloc(sizeof(int)*N);
    unsigned char *closed = calloc(N,1);
    unsigned char *dirs = calloc(N,1);
    for(long i=0;i<N;i++){ g[i]=1e30f; par[i]=-1; }
    hn=0;
    static const int dx[8]={1,-1,0,0,1,1,-1,-1};
    static const int dy[8]={0,0,1,-1,1,-1,1,-1};
    const float SQ2=1.41421356f;
    for(long i=0;i<N;i++) if(src[i]){
        int l=i/(H*W); (void)l;
        g[i]=0; int x=i%W, y=(i/W)%H;
        int hx = x<tx0? tx0-x : (x>tx1? x-tx1:0);
        int hy = y<ty0? ty0-y : (y>ty1? y-ty1:0);
        float h = (hx>hy? (hx-hy)+SQ2*hy : (hy-hx)+SQ2*hx);
        hpush(h,(int)i); dirs[i]=8;
    }
    int goal=-1;
    while(hn>0){
        node n=hpop(); int i=n.idx;
        if(closed[i]) continue; closed[i]=1;
        if(dst[i]){ goal=i; break; }
        int l=i/(H*W), y=(i/W)%H, x=i%W;
        float gi=g[i];
        for(int d=0; d<8; d++){
            int nx=x+dx[d], ny=y+dy[d];
            if(nx<0||ny<0||nx>=W||ny>=H) continue;
            long j=(long)l*H*W+(long)ny*W+nx;
            float c=cost[j]; if(c<0||closed[j]) continue;
            // diagonal: forbid corner cutting through blocked cells
            if(d>=4){ long a=(long)l*H*W+(long)y*W+nx, b=(long)l*H*W+(long)ny*W+x;
                if(cost[a]<0||cost[b]<0) continue; }
            float step = (d<4?1.0f:SQ2)*c;
            if(dirs[i]!=8 && dirs[i]!=d && dirs[i]<8) step+=bend_cost;
            float ng=gi+step;
            if(ng<g[j]){ g[j]=ng; par[j]=i; dirs[j]=d;
                int hx = nx<tx0? tx0-nx : (nx>tx1? nx-tx1:0);
                int hy = ny<ty0? ty0-ny : (ny>ty1? ny-ty1:0);
                float h = (hx>hy? (hx-hy)+SQ2*hy : (hy-hx)+SQ2*hx);
                hpush(ng+h,(int)j); }
        }
        float vm = via_map[(long)y*W+x];
        if(vm>=0){
            for(int l2=0;l2<L;l2++){ if(l2==l) continue;
                long j=(long)l2*H*W+(long)y*W+x;
                float c=cost[j]; if(c<0||closed[j]) continue;
                float ng=gi+via_cost*(1+0.25f*abs(l2-l))+vm+c;
                if(ng<g[j]){ g[j]=ng; par[j]=i; dirs[j]=9;
                    int hx = x<tx0? tx0-x : (x>tx1? x-tx1:0);
                    int hy = y<ty0? ty0-y : (y>ty1? y-ty1:0);
                    float h = (hx>hy? (hx-hy)+SQ2*hy : (hy-hx)+SQ2*hx);
                    hpush(ng+h,(int)j); }
            }
        }
    }
    int len=-1;
    if(goal>=0){ len=0; int k=goal; while(k>=0 && len<maxout){ out[len++]=k; k=par[k]; } }
    free(g); free(par); free(closed); free(dirs);
    return len;
}
