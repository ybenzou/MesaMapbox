# 基于mapbox，python，Mesa和docker完成离散运输的模拟和可视化

# 全局注意点
1. 请注意不要主动修改我们的project_description文件，只允许人为修改，但是每次运行都应该先仔细阅读
2. 注意好项目的包装和命名，用合理的方式区分和打包项目文件，保证项目结构清晰，方便后续对于不同模块的拓展和管理，请把每一个步骤的实现打包成stepn的文件夹，注意正确的引用
3. 除了project_description之外全部使用英文

## 步骤1：
基于mapbox，token='pk.eyJ1IjoieXVhbmJlbiIsImEiOiJjbWViMHpnN3YweTdiMmpweGZmY3hwbGFoIn0.0vk5_ytautxcn_uXeUQoDA' 来搭建可视化路网地图，包含3个兴趣点：
POI_START = {"name": "Jiangmen Jiangsheng Technology Industrial Park", "lon": 113.0820, "lat": 22.5820}
POI_WAYPOINT = {"name": "Hong Kong Wei Jun Engineering Transportation Co., Ltd.", "lon": 113.991175, "lat": 22.427691}
POI_END = {"name": "Lantian North Bus Terminal Rest Area", "lon": 114.2348, "lat": 22.3070}

其中:
POI_START - POI_WAYPOINT 包含两条可运行路线：
1. 通过港珠澳大桥珠海口岸
2. 通过深圳湾
POI_WAYPOINT - POI_END 包含三条可运行路线：
1. await pushAlt([TL_TUNNEL, TSING_SHA]); // 1) 青朗 → 青沙
2. await pushAlt([TSUEN_WAN, CHING_CHEUNG, LUNG_CHEUNG, CWB_RD,SAU_MAU_PING, LIN_TAK, HING_TIN]); // 4)
3. await pushAlt([TSUEN_WAN, W_KOW_CORR]); // 5)

可参考点位：
hzmb:[113.577903,22.207450],         // 港珠澳·珠海口岸
const TL_TUNNEL = [114.009306, 22.441300];      // geo:22.441300,114.009306?z=19 香港青山公路屏山段
const TSING_SHA  = [114.127194, 22.320833]; // 青沙公路 geo:22.320833,114.127194?z=18
const TM_ROAD    = [114.013701, 22.364947];     // 屯门公路 geo:22.364947,114.013701?z=19
const CHING_CHEUNG= [114.144664, 22.340210];// 呈祥道
const LUNG_CHEUNG= [114.168358, 22.341357];     // 龙翔道 geo:22.341357,114.168358?z=19
const CWB_RD     = [114.212365, 22.333716];   // 清水湾道 geo:22.333716,114.212365?z=19
const SAU_MAU_PING = [114.215554, 22.332582]; // 新清水湾/秀茂坪 geo:22.332582,114.215554?z=19
const LIN_TAK    = [114.239381, 22.312892]; // 连德道 geo:22.312892,114.239381?z=19
const HING_TIN  = [114.237548, 22.310385];     // 慶田街 geo:22.310385,114.237548?z=19
const ON_TIN_ST  = [114.2353, 22.3075];     // 安田街
const TSUEN_WAN  = [114.108709, 22.370528];   // 荃湾路代表 geo:22.370528,114.108709?z=18
const W_KOW_CORR = [114.147482, 22.335309];     // 西九龙走廊 geo:22.335309,114.147482?z=19
const E_KOW_CORR = [114.187444, 22.315082];   // 东九龙走廊 geo:22.315082,114.187444?z=17
const KTBYPASS   = [114.206336,22.320930];  // 观塘绕道 geo:22.320930,114.206336?z=17
const LEI_YUE_MUN= [114.234722,22.303889];  // 鲤鱼门道
const KO_CHIU    = [114.240314,22.295312];  // 高超道 geo:22.295312,114.240314?z=19

注意点：
1. 减少mapbox调用，在第一次构建路网后本地化保存路网信息，后续可选择是否读取缓存数据还是调用api
2. 要求地图和路线显示美观，清晰，学术科研风格，注意标记重要点位和路线

预计结果：
1. 可运行的完整代码，运行后产生一个html文件，可完整看到点位和路线

## 步骤2：
基于步骤1构建的3兴趣点，2*3路网，我们基于Mesa来创建运输可视化模拟，包含前后端
我们的任务是：运输100个模块从POI_START途径POI_WAYPOINT到达POI_END

任务描述：
1. 在线下载SVG卡车图片，使用SVG卡车图片来代表我们的卡车
2. 发车间隔合理随机，卡车速度60-80（每一段路线随机速度），卡车路线随机，卡车卸货时间合理随机，每一个步骤都存在一个高斯随机噪声，用一个config文件写明所有的设计
3. POI_START最多允许停靠10车； POI_WAYPOINT最多允许停靠5车； POI_END 最多允许停靠1车
4. 卡车存在5种不同的状态： 1. 未发车（灰色）2.行驶中（蓝色）3.停靠等待中（绿色）4.POI_END卸货中 （橙色）5.已完成（黑色） 6.堵塞车辆（无停靠车位）红色，使用如下框架实现：
    function statusColor(s){
      if (s==='waiting') return '#5cf673';
      if (s==='enroute') return '#0b5fff';
      if (s==='unloading') return '#ff9800';
      if (s==='done') return '#9aa3af';
      return '#9aa3af';
    }
    function truckSVG(color, gid){
      return `<svg class="truck" viewBox="0 0 64 64">
        <defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="${color}"/><stop offset="1" stop-color="${color}"/>
        </linearGradient></defs>
        <rect x="12" y="10" rx="8" ry="8" width="40" height="44" fill="url(#${gid})" stroke="#0f2f6e" stroke-width="2"/>
        <rect x="18" y="14" rx="6" ry="6" width="28" height="16" fill="#eaf2ff" stroke="#0f2f6e" stroke-width="2"/>
        <circle cx="20" cy="56" r="6" fill="#222"/><circle cx="44" cy="56" r="6" fill="#222"/>
        <rect x="30" y="0" width="4" height="12" fill="${color}"/>
      </svg>`;
    }
5. POI_START，POI_WAYPOINT和POI_END还存在一个方框用来显示堵塞车辆
7. 模拟时间可以实时调整（1s真实时间 = 1到500 模拟时间）
8. 

预计结果：
1. 运行后，可以打开一个网页，允许用户设置运行速度，点击运行按钮后，开始一辆一辆发车，在地图上观察到车辆的逐步运行
2. 存在清晰的图例，用于追踪每一个车辆的发车时间，每一段路程的平均速度，到达每一个站点的时间，在每一个站点等待的时间，卸货的时间，最终完成的时间