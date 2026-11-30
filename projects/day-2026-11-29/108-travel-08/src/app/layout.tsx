import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "단양 패러글라이딩 여행 페이지",
  description: "단양 패러글라이딩 체험과 하늘 풍경을 기록하고, 사진을 파일로 업로드할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
