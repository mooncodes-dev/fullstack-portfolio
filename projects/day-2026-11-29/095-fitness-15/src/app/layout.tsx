import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "발 건강 걷기 페이지",
  description: "발 건강을 위한 걷기법과 신발 정보를 기록하고, 걷기 사진을 파일로 업로드할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
