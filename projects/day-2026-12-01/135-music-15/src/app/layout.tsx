import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "동요 추천 사이트",
  description: "아이들과 부르는 동요를 추천하고, 동요 사진을 파일로 업로드할 수 있다. 방문자가 동요에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
